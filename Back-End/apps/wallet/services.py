"""Wallet operations. Every balance change goes through `_apply` (row lock + ledger entry), so balances never drift."""
from __future__ import annotations

import hashlib
import logging
from decimal import ROUND_DOWN, Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.common.exceptions import AppError
from apps.common.i18n import L

from .models import TopUpRequest, Wallet, WalletTransaction

logger = logging.getLogger("botdelus.wallet")

ALLOWED_RECEIPT_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic", "application/pdf"}
MAX_RECEIPT_BYTES = 10 * 1024 * 1024
CENT = Decimal("0.01")


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT)


def get_wallet(user) -> Wallet:
    wallet = Wallet.objects.filter(user=user).first()
    if wallet is None:
        wallet, _ = Wallet.objects.get_or_create(user=user)
    return wallet


@transaction.atomic
def _apply(wallet: Wallet, *, unit: str, amount: Decimal, kind: str, description: str = "", meta: dict | None = None):
    locked = Wallet.objects.select_for_update().get(pk=wallet.pk)
    if unit == WalletTransaction.Unit.MONEY:
        new_value = money(locked.balance + amount)
        if new_value < 0:
            raise AppError("wallet.insufficient_funds", 400)
        locked.balance = new_value
        locked.save(update_fields=["balance", "updated_at"])
    else:
        new_value = locked.coins + int(amount)
        if new_value < 0:
            raise AppError("wallet.insufficient_coins", 400)
        locked.coins = new_value
        locked.save(update_fields=["coins", "updated_at"])
    wallet.balance, wallet.coins = locked.balance, locked.coins
    return WalletTransaction.objects.create(wallet=locked, kind=kind, unit=unit, amount=amount, balance_after=new_value,
                                            description=description[:255], meta=meta or {})


# --------------------------------------------------------------------------- coins → money
def convert_coins(user, coins: int) -> dict:
    if coins < settings.WALLET_MIN_CONVERT_COINS:
        raise AppError("wallet.convert_minimum", field="coins", min=settings.WALLET_MIN_CONVERT_COINS)
    wallet = get_wallet(user)
    amount = (Decimal(coins) / Decimal(settings.WALLET_COINS_PER_UNIT)).quantize(CENT, rounding=ROUND_DOWN)
    if amount <= 0:
        raise AppError("wallet.convert_minimum", field="coins", min=settings.WALLET_MIN_CONVERT_COINS)
    with transaction.atomic():
        _apply(wallet, unit=WalletTransaction.Unit.COINS, amount=Decimal(-coins), kind=WalletTransaction.Kind.CONVERT,
               description=f"-{coins} coins → {amount} {settings.WALLET_CURRENCY}")
        _apply(wallet, unit=WalletTransaction.Unit.MONEY, amount=amount, kind=WalletTransaction.Kind.CONVERT,
               description=f"{coins} coins → +{amount} {settings.WALLET_CURRENCY}", meta={"coins": coins})
    return {"coins": coins, "amount": str(amount), "balance": str(wallet.balance), "coins_left": wallet.coins}


# --------------------------------------------------------------------------- referrals
def attach_referral(user, code: str | None) -> None:
    """Remember who invited a new user (from the shared link). The reward comes after e-mail verification."""
    code = (code or "").strip().upper()
    if not code:
        return
    inviter = Wallet.objects.filter(referral_code=code).select_related("user").first()
    if inviter is None or inviter.user_id == user.pk:
        return
    wallet = get_wallet(user)
    if wallet.referred_by_id is None:
        wallet.referred_by = inviter
        wallet.save(update_fields=["referred_by", "updated_at"])


def reward_referral(user) -> bool:
    """Pay the inviter (and a welcome bonus to the newcomer) once the newcomer is a real, verified person."""
    with transaction.atomic():
        wallet = Wallet.objects.select_for_update().filter(user=user).select_related("referred_by__user").first()
        if wallet is None or wallet.referred_by is None or wallet.referral_rewarded:
            return False
        inviter = wallet.referred_by
        today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        rewarded_today = WalletTransaction.objects.filter(wallet=inviter, kind=WalletTransaction.Kind.REFERRAL,
                                                          created_at__gte=today).count()
        wallet.referral_rewarded = True
        wallet.save(update_fields=["referral_rewarded", "updated_at"])
        if rewarded_today < settings.REFERRAL_DAILY_LIMIT and settings.REFERRAL_REWARD_COINS:
            _apply(inviter, unit=WalletTransaction.Unit.COINS, amount=Decimal(settings.REFERRAL_REWARD_COINS),
                   kind=WalletTransaction.Kind.REFERRAL, description=f"Invited {user.email}",
                   meta={"invitee_id": str(user.pk)})
        if settings.REFERRAL_WELCOME_COINS:
            _apply(wallet, unit=WalletTransaction.Unit.COINS, amount=Decimal(settings.REFERRAL_WELCOME_COINS),
                   kind=WalletTransaction.Kind.WELCOME, description="Welcome bonus for joining by invitation")
    from apps.notifications.services import notify

    notify(inviter.user, kind="info", title=L(f"+{settings.REFERRAL_REWARD_COINS} coins 🎉", f"+{settings.REFERRAL_REWARD_COINS} коинов 🎉"),
           body=L(f"{user.email} joined BotDelus with your link.", f"{user.email} зарегистрировался по вашей ссылке."))
    return True


def referral_link(wallet: Wallet) -> str:
    return f"{settings.FRONTEND_URL}/auth/register?ref={wallet.referral_code}"


# --------------------------------------------------------------------------- top-ups
def payment_details(language: str) -> str:
    if language == "ru":
        return settings.WALLET_PAYMENT_DETAILS_RU
    if language == "tg":
        return settings.WALLET_PAYMENT_DETAILS_TG
    return settings.WALLET_PAYMENT_DETAILS_EN


def create_topup(user, *, amount, upload) -> TopUpRequest:
    amount = money(amount)
    if amount < money(settings.WALLET_TOPUP_MIN) or amount > money(settings.WALLET_TOPUP_MAX):
        raise AppError("wallet.topup_amount", field="amount", min=settings.WALLET_TOPUP_MIN, max=settings.WALLET_TOPUP_MAX)
    mime = (getattr(upload, "content_type", "") or "").lower()
    if mime not in ALLOWED_RECEIPT_TYPES:
        raise AppError("wallet.receipt_type", field="receipt")
    if upload.size > MAX_RECEIPT_BYTES:
        raise AppError("wallet.receipt_size", field="receipt")
    raw = upload.read()
    upload.seek(0)
    digest = hashlib.sha256(raw).hexdigest()
    if TopUpRequest.objects.filter(receipt_hash=digest).exclude(status=TopUpRequest.Status.REJECTED).exists():
        raise AppError("wallet.receipt_duplicate", 409, field="receipt")
    wallet = get_wallet(user)
    if TopUpRequest.objects.filter(wallet=wallet, status__in=[TopUpRequest.Status.CHECKING, TopUpRequest.Status.REVIEW]).count() >= 3:
        raise AppError("wallet.too_many_pending", 429)
    topup = TopUpRequest.objects.create(wallet=wallet, amount=amount, receipt=upload, receipt_hash=digest, mime_type=mime)
    from .tasks import process_topup_task

    transaction.on_commit(lambda: process_topup_task.delay(str(topup.pk)))
    return topup


def process_topup(topup_id: str) -> TopUpRequest:
    """AI reads the receipt first; anything it cannot confirm goes to the managers' Telegram group."""
    from . import receipts, telegram_review

    topup = TopUpRequest.objects.select_related("wallet__user").get(pk=topup_id)
    if topup.status != TopUpRequest.Status.CHECKING:
        return topup
    verdict = receipts.analyze(topup)
    topup.ai_result = verdict
    topup.transaction_ref = (verdict.get("read") or {}).get("transaction_id") or ""
    topup.save(update_fields=["ai_result", "transaction_ref", "updated_at"])
    if verdict.get("decision") == "approve":
        topup = approve_topup(topup, decided_by="ai")
        if telegram_review.configured():
            try:
                telegram_review.send_auto_approved(topup)
            except Exception:  # the money is already credited — the group post is informational
                logger.exception("Could not post auto-approved top-up %s to Telegram", topup.pk)
        return topup
    topup.status = TopUpRequest.Status.REVIEW
    topup.save(update_fields=["status", "updated_at"])
    if telegram_review.configured():
        try:
            telegram_review.send_for_review(topup)
        except Exception:  # the request stays in "review" and is visible to staff in the admin
            logger.exception("Could not send top-up %s to Telegram", topup.pk)
    return topup


def approve_topup(topup: TopUpRequest, *, decided_by: str) -> TopUpRequest:
    with transaction.atomic():
        topup = TopUpRequest.objects.select_for_update().select_related("wallet__user").get(pk=topup.pk)
        if topup.status in (TopUpRequest.Status.APPROVED, TopUpRequest.Status.REJECTED):
            return topup
        _apply(topup.wallet, unit=WalletTransaction.Unit.MONEY, amount=topup.amount, kind=WalletTransaction.Kind.TOPUP,
               description=f"Top-up #{topup.number}", meta={"topup_id": str(topup.pk), "decided_by": decided_by})
        topup.status, topup.decided_by, topup.decided_at = TopUpRequest.Status.APPROVED, decided_by[:120], timezone.now()
        topup.save(update_fields=["status", "decided_by", "decided_at", "updated_at"])
    _notify_owner(topup, approved=True)
    return topup


def reject_topup(topup: TopUpRequest, *, decided_by: str, reason: str = "") -> TopUpRequest:
    with transaction.atomic():
        topup = TopUpRequest.objects.select_for_update().select_related("wallet__user").get(pk=topup.pk)
        if topup.status in (TopUpRequest.Status.APPROVED, TopUpRequest.Status.REJECTED):
            return topup
        topup.status, topup.decided_by, topup.decided_at = TopUpRequest.Status.REJECTED, decided_by[:120], timezone.now()
        topup.reject_reason = reason.strip()[:1000]
        topup.save(update_fields=["status", "decided_by", "decided_at", "reject_reason", "updated_at"])
    _notify_owner(topup, approved=False)
    return topup


def _notify_owner(topup: TopUpRequest, *, approved: bool):
    from apps.notifications.services import notify, send_wallet_topup_email

    user = topup.wallet.user
    currency = settings.WALLET_CURRENCY
    if approved:
        notify(user, kind="billing", title=L(f"+{topup.amount} {currency} on your balance", f"+{topup.amount} {currency} на балансе"),
               body=L(f"Top-up #{topup.number} is confirmed.", f"Пополнение #{topup.number} подтверждено."))
    else:
        notify(user, kind="billing", title=L(f"Top-up #{topup.number} was declined", f"Пополнение #{topup.number} отклонено"),
               body=L(topup.reject_reason or "Open the wallet for details.", topup.reject_reason or "Подробности в кошельке."))
    send_wallet_topup_email(topup, approved=approved)


# --------------------------------------------------------------------------- paying with the balance
def pay_invoice(invoice, user) -> None:
    """Pay a plan invoice from the wallet balance (converted from the billing currency)."""
    rate = Decimal(str(settings.WALLET_RATE_FROM_BILLING))
    amount = money(invoice.amount * rate)
    _apply(get_wallet(user), unit=WalletTransaction.Unit.MONEY, amount=-amount, kind=WalletTransaction.Kind.PURCHASE,
           description=f"Plan {invoice.plan.code.title()} × {invoice.months} mo ({invoice.number})",
           meta={"invoice_id": str(invoice.pk)})
