"""Receipt check: a vision model *reads* the receipt, strict server-side rules *decide*.

The model never approves money by itself — it only extracts facts. Auto-approval needs every rule to pass;
anything doubtful (or AI being unavailable) goes to a human in the Telegram group.
"""
from __future__ import annotations

import base64
import logging
import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.utils import timezone

from apps.common.text import extract_json, truncate

logger = logging.getLogger("botdelus.wallet")

PROMPT = """You verify bank / mobile-wallet transfer receipts (screenshots or photos) for a payment service.
Read the image carefully and answer ONLY with JSON:
{"is_receipt": true/false, "successful": true/false (the transfer is completed, not pending/failed),
 "amount": number or null, "currency": "TJS/USD/RUB/..." or null,
 "recipient": "recipient name, phone or card exactly as shown" or null, "recipient_card_last4": "1234" or null,
 "datetime": "YYYY-MM-DD HH:MM" or null, "transaction_id": "operation / receipt number" or null,
 "bank": "bank or app name" or null,
 "edited_signs": true/false (misaligned digits, different fonts, cut/pasted areas, blur around numbers),
 "confidence": 0.0-1.0 (how sure you are that the facts above are correct and the receipt is genuine),
 "notes": "short explanation"}"""

TJS_ALIASES = {"TJS", "SOMONI", "СОМОНИ", "СОМОНӢ", "СМН", "SM", "С", "СОМ"}


def _number(value) -> Decimal | None:
    if value is None:
        return None
    text = re.sub(r"[^\d,.\-]", "", str(value)).replace(",", ".")
    if text.count(".") > 1:  # "1.500.00" → thousands separators
        head, _, tail = text.rpartition(".")
        text = head.replace(".", "") + "." + tail
    try:
        return Decimal(text).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _currency(value) -> str:
    code = str(value or "").strip().upper().rstrip(".")
    return "TJS" if code in TJS_ALIASES else code


def _when(value) -> datetime | None:
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d", "%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            return timezone.make_aware(datetime.strptime(str(value).strip(), fmt))
        except (TypeError, ValueError):
            continue
    return None


def _validate(text: str) -> dict:
    data = extract_json(text)
    if not isinstance(data, dict) or "is_receipt" not in data:
        raise ValueError("receipt JSON expected")
    return data


def _read(topup) -> tuple[dict | None, str]:
    from apps.ai.router import AIUnavailableError
    from apps.ai.services import run_completion

    if not topup.mime_type.startswith("image/"):
        return None, "pdf"
    topup.receipt.open("rb")
    try:
        encoded = base64.b64encode(topup.receipt.read()).decode()
    finally:
        topup.receipt.close()
    content = [{"type": "text", "text": f"{PROMPT}\nThe customer says they paid {topup.amount} {settings.WALLET_CURRENCY}."},
               {"type": "image_url", "image_url": {"url": f"data:{topup.mime_type};base64,{encoded}"}}]
    try:
        result = run_completion([{"role": "user", "content": content}], feature="wallet_receipt", user=topup.wallet.user,
                                temperature=0, max_tokens=700, validator=_validate, user_cap=False, vision=True,
                                strategy="fast")  # OCR needs speed, not deep reasoning
    except AIUnavailableError:
        return None, "ai_unavailable"
    return result.parsed, f"{result.provider}:{result.model}"


def analyze(topup) -> dict:
    """Returns {"decision": "approve" | "review", "reasons": [...], "read": {...}, "model": "..."}."""
    from .models import TopUpRequest

    if not settings.WALLET_AI_AUTO_APPROVE:
        return {"decision": "review", "reasons": ["auto_approve_off"], "read": {}, "model": ""}
    try:
        read, model = _read(topup)
    except Exception:  # pragma: no cover - never lose a top-up because of the checker
        logger.exception("Receipt analysis crashed for %s", topup.pk)
        read, model = None, "error"
    if read is None:
        return {"decision": "review", "reasons": [model], "read": {}, "model": ""}

    reasons = []
    amount = _number(read.get("amount"))
    if not read.get("is_receipt"):
        reasons.append("not_a_receipt")
    if not read.get("successful", True):
        reasons.append("not_completed")
    if read.get("edited_signs"):
        reasons.append("edited_signs")
    if amount is None or abs(amount - topup.amount) > Decimal("0.01"):
        reasons.append("amount_mismatch")
    if _currency(read.get("currency")) not in ("", settings.WALLET_CURRENCY.upper()):
        reasons.append("currency_mismatch")
    if topup.amount > Decimal(str(settings.WALLET_AI_MAX_AUTO_AMOUNT)):
        reasons.append("amount_above_auto_limit")
    try:
        confidence = float(read.get("confidence") or 0)
    except (TypeError, ValueError):
        confidence = 0.0
    if confidence < settings.WALLET_AI_MIN_CONFIDENCE:
        reasons.append("low_confidence")

    targets = [t.strip().lower() for t in settings.WALLET_RECIPIENT_MATCH if t.strip()]
    recipient = f"{read.get('recipient') or ''} {read.get('recipient_card_last4') or ''}".lower()
    if not targets:
        reasons.append("recipient_rules_not_configured")
    elif not any(target in recipient for target in targets):
        reasons.append("recipient_mismatch")

    moment = _when(read.get("datetime"))
    now = timezone.now()
    if moment is None:
        reasons.append("no_date")
    elif moment < now - timedelta(hours=settings.WALLET_RECEIPT_MAX_AGE_HOURS) or moment > now + timedelta(days=1):
        reasons.append("date_out_of_range")

    reference = truncate(str(read.get("transaction_id") or "").strip(), 120, "")
    if not reference:
        reasons.append("no_transaction_id")
    elif TopUpRequest.objects.filter(transaction_ref__iexact=reference, status=TopUpRequest.Status.APPROVED).exclude(pk=topup.pk).exists():
        reasons.append("transaction_already_used")

    read["transaction_id"] = reference
    return {"decision": "review" if reasons else "approve", "reasons": reasons, "read": read, "model": model}


REASON_TEXT = {
    "not_a_receipt": "не похоже на чек", "not_completed": "перевод не завершён", "edited_signs": "признаки редактирования",
    "amount_mismatch": "сумма не совпадает", "currency_mismatch": "другая валюта", "amount_above_auto_limit": "сумма выше лимита авто-проверки",
    "low_confidence": "AI не уверен", "recipient_rules_not_configured": "не задан получатель (WALLET_RECIPIENT_MATCH)",
    "recipient_mismatch": "получатель не совпадает", "no_date": "нет даты", "date_out_of_range": "дата слишком старая",
    "no_transaction_id": "нет номера операции", "transaction_already_used": "этот номер операции уже использован",
    "ai_unavailable": "AI недоступен", "pdf": "PDF — проверка вручную", "auto_approve_off": "авто-проверка выключена",
    "error": "ошибка проверки",
}


def explain(reasons: list[str]) -> str:
    return ", ".join(REASON_TEXT.get(r, r) for r in reasons) or "—"
