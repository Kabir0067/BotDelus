"""Managers review doubtful top-ups in a Telegram group: ✅ Accept / ❌ Decline (+ reason as a reply)."""
from __future__ import annotations

import hashlib
import html
import json
import logging
import mimetypes

import httpx
from django.conf import settings
from django.utils import timezone

from .models import TopUpRequest
from .receipts import explain

logger = logging.getLogger("botdelus.wallet")
_client: httpx.Client | None = None


def configured() -> bool:
    return bool(settings.WALLET_TELEGRAM_BOT_TOKEN and settings.WALLET_TELEGRAM_CHAT_ID)


def webhook_secret() -> str:
    return hashlib.sha256(f"wallet:{settings.WALLET_TELEGRAM_BOT_TOKEN}".encode()).hexdigest()[:32]


def _http() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(timeout=httpx.Timeout(30, connect=8))
    return _client


def api(method: str, data: dict | None = None, files: dict | None = None, timeout: float = 30):
    url = f"{settings.TELEGRAM_API_BASE}/bot{settings.WALLET_TELEGRAM_BOT_TOKEN}/{method}"
    if files:
        response = _http().post(url, data={k: v if isinstance(v, str) else json.dumps(v) for k, v in (data or {}).items()},
                                files=files, timeout=timeout)
    else:
        response = _http().post(url, json=data or {}, timeout=timeout)
    body = response.json()
    if not body.get("ok"):
        raise RuntimeError(f"Telegram {method}: {body.get('description')}")
    return body["result"]


def _caption(topup: TopUpRequest, footer: str = "") -> str:
    user = topup.wallet.user
    read = (topup.ai_result or {}).get("read") or {}
    ai_line = "—"
    if read:
        ai_line = (f"{read.get('amount') or '?'} {read.get('currency') or ''} · {html.escape(str(read.get('recipient') or '?'))}"
                   f" · {html.escape(str(read.get('datetime') or '?'))} · №{html.escape(str(read.get('transaction_id') or '?'))}")
    lines = [
        f"🧾 <b>Пополнение #{topup.number}</b>",
        f"👤 {html.escape(user.email)}",
        f"💰 Заявлено: <b>{topup.amount} {settings.WALLET_CURRENCY}</b>",
        f"🤖 AI прочитал: {ai_line}",
    ]
    if topup.decided_by != "ai":
        lines.append(f"⚠️ Почему вручную: {html.escape(explain((topup.ai_result or {}).get('reasons') or []))}")
    lines += [
        f"🕒 {timezone.localtime(topup.created_at).strftime('%d.%m.%Y %H:%M')}",
    ]
    if footer:
        lines += ["", footer]
    return "\n".join(lines)[:1024]


def _keyboard(topup: TopUpRequest) -> dict:
    return {"inline_keyboard": [[
        {"text": f"✅ Принять {topup.amount} {settings.WALLET_CURRENCY}", "callback_data": f"wt:a:{topup.pk}"},
        {"text": "❌ Отклонить", "callback_data": f"wt:r:{topup.pk}"},
    ]]}


def _send_receipt(file_field, mime: str, payload: dict) -> dict:
    """Posts the receipt itself (photo, or a document for PDF/HEIC) with the caption to the managers' group."""
    file_field.open("rb")
    try:
        content = file_field.read()
    finally:
        file_field.close()
    mime = mime or mimetypes.guess_type(file_field.name)[0] or "application/octet-stream"
    is_image = mime.startswith("image/") and mime != "image/heic"
    method, field = ("sendPhoto", "photo") if is_image else ("sendDocument", "document")
    name = file_field.name.rsplit("/", 1)[-1]
    try:
        return api(method, {"chat_id": settings.WALLET_TELEGRAM_CHAT_ID, **payload}, files={field: (name, content, mime)})
    except RuntimeError:
        if method != "sendPhoto":
            raise
        # Telegram rejects some photos (too big / odd dimensions) — the same file as a document always goes through.
        return api("sendDocument", {"chat_id": settings.WALLET_TELEGRAM_CHAT_ID, **payload}, files={"document": (name, content, mime)})


def send_for_review(topup: TopUpRequest) -> None:
    message = _send_receipt(topup.receipt, topup.mime_type,
                            {"caption": _caption(topup), "parse_mode": "HTML", "reply_markup": _keyboard(topup)})
    TopUpRequest.objects.filter(pk=topup.pk).update(telegram_chat_id=str(settings.WALLET_TELEGRAM_CHAT_ID),
                                                    telegram_message_id=message["message_id"])


def send_auto_approved(topup: TopUpRequest) -> None:
    """Top-ups confirmed by AI are posted too, so managers see every receipt and every confirmation."""
    message = _send_receipt(topup.receipt, topup.mime_type,
                            {"caption": _caption(topup, "✅ <b>Подтверждено автоматически</b> (AI) — баланс пополнен"),
                             "parse_mode": "HTML"})
    TopUpRequest.objects.filter(pk=topup.pk).update(telegram_chat_id=str(settings.WALLET_TELEGRAM_CHAT_ID),
                                                    telegram_message_id=message["message_id"])


# --------------------------------------------------------------------------- plan invoices (bank transfer)
def _invoice_caption(invoice, footer: str = "") -> str:
    lines = [
        f"🧾 <b>Оплата тарифа {html.escape(invoice.number)}</b>",
        f"🏢 {html.escape(invoice.workspace.name)}",
        f"📦 {html.escape(invoice.plan.code.title())} × {invoice.months} мес.",
        f"💰 <b>{invoice.amount} {invoice.currency}</b>",
        f"🕒 {timezone.localtime(invoice.receipt_uploaded_at or invoice.created_at).strftime('%d.%m.%Y %H:%M')}",
    ]
    if footer:
        lines += ["", footer]
    return "\n".join(lines)[:1024]


def send_invoice_for_review(invoice) -> None:
    _send_receipt(invoice.receipt, "", {
        "caption": _invoice_caption(invoice), "parse_mode": "HTML",
        "reply_markup": {"inline_keyboard": [[
            {"text": f"✅ Подтвердить {invoice.amount} {invoice.currency}", "callback_data": f"wi:a:{invoice.pk}"},
            {"text": "❌ Отклонить", "callback_data": f"wi:r:{invoice.pk}"},
        ]]},
    })


def _handle_invoice(callback: dict, action: str, invoice_id: str, user: dict) -> None:
    from apps.billing import payments
    from apps.billing.models import Invoice
    from apps.common.exceptions import AppError

    message = callback.get("message") or {}
    invoice = Invoice.objects.select_related("workspace", "plan").filter(pk=invoice_id).first()
    if invoice is None or invoice.status not in (Invoice.Status.PENDING, Invoice.Status.UNDER_REVIEW):
        api("answerCallbackQuery", {"callback_query_id": callback["id"], "text": "Уже обработано"})
        return
    who = html.escape(_reviewer(user).split(":", 1)[1])
    try:
        if action == "a":
            payments.mark_paid(invoice, note=f"Telegram: {_reviewer(user)}")
            footer, answer = f"✅ <b>Подтверждено</b> — {who}", "Тариф активирован ✅"
        else:
            payments.reject(invoice, reviewer=None, note=f"Telegram: {_reviewer(user)}")
            footer, answer = f"❌ <b>Отклонено</b> — {who}", "Оплата отклонена"
    except AppError:
        api("answerCallbackQuery", {"callback_query_id": callback["id"], "text": "Уже обработано"})
        return
    invoice.refresh_from_db()
    try:
        api("editMessageCaption", {"chat_id": (message.get("chat") or {}).get("id"), "message_id": message.get("message_id"),
                                   "caption": _invoice_caption(invoice, footer), "parse_mode": "HTML",
                                   "reply_markup": {"inline_keyboard": []}})
    except Exception:
        logger.warning("Could not edit invoice review message for %s", invoice.pk, exc_info=True)
    api("answerCallbackQuery", {"callback_query_id": callback["id"], "text": answer})


def _reviewer(user: dict) -> str:
    return f"telegram:@{user.get('username')}" if user.get("username") else f"telegram:{user.get('first_name', '')} ({user.get('id')})"


def _allowed(chat_id, user: dict) -> bool:
    if str(chat_id) != str(settings.WALLET_TELEGRAM_CHAT_ID):
        return False
    admins = [a.strip() for a in settings.WALLET_TELEGRAM_ADMIN_IDS if a.strip()]
    return not admins or str(user.get("id")) in admins or (user.get("username") or "") in admins


def _finish(topup: TopUpRequest, footer: str):
    try:
        api("editMessageCaption", {"chat_id": topup.telegram_chat_id, "message_id": topup.telegram_message_id,
                                   "caption": _caption(topup, footer), "parse_mode": "HTML", "reply_markup": {"inline_keyboard": []}})
    except Exception:  # the decision is saved even if Telegram refuses the edit
        logger.warning("Could not edit review message for %s", topup.pk, exc_info=True)


def handle_update(update: dict) -> None:
    from . import services

    callback = update.get("callback_query")
    if callback:
        data = str(callback.get("data") or "")
        message = callback.get("message") or {}
        user = callback.get("from") or {}
        if not data.startswith(("wt:", "wi:")):
            return
        if not _allowed((message.get("chat") or {}).get("id"), user):
            api("answerCallbackQuery", {"callback_query_id": callback["id"], "text": "⛔ Нет прав", "show_alert": True})
            return
        prefix, action, topup_id = data.split(":", 2)
        if prefix == "wi":
            _handle_invoice(callback, action, topup_id, user)
            return
        topup = TopUpRequest.objects.select_related("wallet__user").filter(pk=topup_id).first()
        if topup is None or topup.status != TopUpRequest.Status.REVIEW:
            api("answerCallbackQuery", {"callback_query_id": callback["id"], "text": "Уже обработано"})
            return
        if action == "a":
            services.approve_topup(topup, decided_by=_reviewer(user))
            topup.refresh_from_db()
            _finish(topup, f"✅ <b>Принято</b> — {html.escape(_reviewer(user).split(':', 1)[1])}")
            api("answerCallbackQuery", {"callback_query_id": callback["id"], "text": "Баланс пополнен ✅"})
        elif action == "r":
            prompt = api("sendMessage", {
                "chat_id": topup.telegram_chat_id, "reply_to_message_id": topup.telegram_message_id,
                "text": f"✍️ Причина отказа для #{topup.number}? Ответьте на это сообщение (или «-» без причины).",
                "reply_markup": {"force_reply": True, "selective": True, "input_field_placeholder": "Причина отказа…"},
            })
            TopUpRequest.objects.filter(pk=topup.pk).update(telegram_prompt_id=prompt["message_id"])
            api("answerCallbackQuery", {"callback_query_id": callback["id"], "text": "Напишите причину ответом"})
        return

    message = update.get("message") or {}
    reply_to = message.get("reply_to_message") or {}
    if not reply_to or not message.get("text"):
        return
    chat_id = (message.get("chat") or {}).get("id")
    if not _allowed(chat_id, message.get("from") or {}):
        return
    topup = (TopUpRequest.objects.select_related("wallet__user")
             .filter(telegram_chat_id=str(chat_id), telegram_prompt_id=reply_to.get("message_id"),
                     status=TopUpRequest.Status.REVIEW).first())
    if topup is None:
        return
    reason = "" if message["text"].strip() in {"-", "—"} else message["text"].strip()
    services.reject_topup(topup, decided_by=_reviewer(message.get("from") or {}), reason=reason)
    topup.refresh_from_db()
    footer = f"❌ <b>Отклонено</b> — {html.escape(_reviewer(message.get('from') or {}).split(':', 1)[1])}"
    if reason:
        footer += f"\nПричина: {html.escape(reason)}"
    _finish(topup, footer)
    api("sendMessage", {"chat_id": chat_id, "reply_to_message_id": message["message_id"],
                        "text": f"Готово: #{topup.number} отклонён, клиент получил письмо ✉️"})
