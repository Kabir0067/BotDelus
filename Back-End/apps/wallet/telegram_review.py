"""Managers review doubtful top-ups in a Telegram group: ✅ Accept / ❌ Decline (+ reason as a reply)."""
from __future__ import annotations

import hashlib
import html
import json
import logging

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
        f"⚠️ Почему вручную: {html.escape(explain((topup.ai_result or {}).get('reasons') or []))}",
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


def send_for_review(topup: TopUpRequest) -> None:
    chat = settings.WALLET_TELEGRAM_CHAT_ID
    topup.receipt.open("rb")
    try:
        content = topup.receipt.read()
    finally:
        topup.receipt.close()
    is_image = topup.mime_type.startswith("image/") and topup.mime_type != "image/heic"
    method, field = ("sendPhoto", "photo") if is_image else ("sendDocument", "document")
    name = topup.receipt.name.rsplit("/", 1)[-1]
    message = api(method, {"chat_id": chat, "caption": _caption(topup), "parse_mode": "HTML", "reply_markup": _keyboard(topup)},
                  files={field: (name, content, topup.mime_type or "application/octet-stream")})
    TopUpRequest.objects.filter(pk=topup.pk).update(telegram_chat_id=str(chat), telegram_message_id=message["message_id"])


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
        if not data.startswith("wt:"):
            return
        if not _allowed((message.get("chat") or {}).get("id"), user):
            api("answerCallbackQuery", {"callback_query_id": callback["id"], "text": "⛔ Нет прав", "show_alert": True})
            return
        _, action, topup_id = data.split(":", 2)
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
