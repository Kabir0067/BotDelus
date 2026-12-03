"""Paying for BotDelus plans: bank transfer with receipt review, or Stripe Checkout."""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import time
from decimal import ROUND_HALF_UP, Decimal

import httpx
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.common.exceptions import AppError
from apps.common.i18n import L

from .models import Invoice, Plan
from .services import set_plan

logger = logging.getLogger("botdelus.billing")
DISCOUNTS = {12: Decimal("0.20"), 6: Decimal("0.10")}
RECEIPT_TYPES = (".jpg", ".jpeg", ".png", ".pdf", ".webp", ".heic")
STRIPE_API = "https://api.stripe.com/v1"


def price_for(plan: Plan, months: int) -> Decimal:
    total = plan.price_monthly * months
    for threshold, discount in sorted(DISCOUNTS.items(), reverse=True):
        if months >= threshold:
            total *= (1 - discount)
            break
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def providers() -> dict:
    return {"wallet": True, "manual": settings.PAYMENT_MANUAL_ENABLED, "stripe": bool(settings.STRIPE_SECRET_KEY)}


def _number() -> str:
    return f"BD-{timezone.now():%y%m%d}-{secrets.token_hex(3).upper()}"


def create_invoice(workspace, user, *, plan_code: str, months: int, provider: str) -> Invoice:
    plan = Plan.objects.filter(code=plan_code, is_public=True).first()
    if plan is None:
        raise AppError("billing.plan_not_found", 404, field="plan")
    if plan.price_monthly <= 0:
        raise AppError("payments.free_plan", field="plan")
    if not providers().get(provider):
        raise AppError("payments.provider_unavailable", field="provider")
    if provider == Invoice.Provider.WALLET:  # check the balance before creating anything
        from apps.wallet.services import get_wallet, money

        needed = money(price_for(plan, months) * Decimal(str(settings.WALLET_RATE_FROM_BILLING)))
        if get_wallet(user).balance < needed:
            raise AppError("wallet.insufficient_funds", 400)
    for _ in range(5):
        try:
            with transaction.atomic():
                invoice = Invoice.objects.create(number=_number(), workspace=workspace, plan=plan, months=months,
                                                 amount=price_for(plan, months), currency=settings.BILLING_CURRENCY,
                                                 provider=provider, created_by=user)
            break
        except IntegrityError:  # pragma: no cover - number collision
            continue
    if provider == Invoice.Provider.STRIPE:
        stripe_checkout(invoice, user)
    if provider == Invoice.Provider.WALLET:
        from apps.wallet.services import pay_invoice

        with transaction.atomic():
            pay_invoice(invoice, user)  # raises "insufficient funds" and rolls back if the balance is too low
            invoice = mark_paid(invoice, note="Paid from the BotDelus balance", reference="wallet")
    return invoice


def stripe_checkout(invoice: Invoice, user=None):
    base = settings.FRONTEND_URL
    data = {
        "mode": "payment",
        "success_url": f"{base}/billing?invoice={invoice.pk}&status=success",
        "cancel_url": f"{base}/billing?invoice={invoice.pk}&status=canceled",
        "client_reference_id": str(invoice.pk),
        "metadata[invoice_id]": str(invoice.pk),
        "line_items[0][quantity]": "1",
        "line_items[0][price_data][currency]": invoice.currency.lower(),
        "line_items[0][price_data][unit_amount]": str(int(invoice.amount * 100)),
        "line_items[0][price_data][product_data][name]": f"BotDelus {invoice.plan.code.title()} × {invoice.months}",
    }
    if user is not None and getattr(user, "email", ""):
        data["customer_email"] = user.email
    from apps.ai.clients import get_http_client

    try:
        response = get_http_client().post(f"{STRIPE_API}/checkout/sessions", data=data, timeout=30,
                                          headers={"Authorization": f"Bearer {settings.STRIPE_SECRET_KEY}"})
    except httpx.HTTPError as exc:
        raise AppError("payments.stripe_error", 502) from exc
    if response.status_code >= 400:
        logger.error("Stripe error: %s", response.text[:300])
        raise AppError("payments.stripe_error", 502)
    session = response.json()
    invoice.provider_ref = session.get("id", "")
    invoice.checkout_url = session.get("url", "")
    invoice.save(update_fields=["provider_ref", "checkout_url", "updated_at"])


@transaction.atomic
def mark_paid(invoice: Invoice, *, reviewer=None, note: str = "", reference: str = "") -> Invoice:
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.status == Invoice.Status.PAID:
        return invoice
    invoice.status = Invoice.Status.PAID
    invoice.paid_at = timezone.now()
    invoice.reviewed_by, invoice.reviewed_at, invoice.review_note = reviewer, timezone.now(), note[:500]
    if reference:
        invoice.provider_ref = reference[:255]
    invoice.save()
    set_plan(invoice.workspace, invoice.plan.code, days=30 * invoice.months, note=f"Invoice {invoice.number}")
    from apps.notifications.services import notify_workspace

    notify_workspace(invoice.workspace, kind="billing",
                     title=L(f"Plan {invoice.plan.code.title()} is active", f"Тариф {invoice.plan.code.title()} активен"),
                     body=L(f"Payment {invoice.number} confirmed. Thank you!",
                            f"Оплата {invoice.number} подтверждена. Спасибо!"),
                     data={"invoice_id": str(invoice.pk)})
    return invoice


def reject(invoice: Invoice, *, reviewer, note: str = "") -> Invoice:
    if invoice.status not in (Invoice.Status.PENDING, Invoice.Status.UNDER_REVIEW):
        raise AppError("payments.invalid_state")
    invoice.status = Invoice.Status.REJECTED
    invoice.reviewed_by, invoice.reviewed_at, invoice.review_note = reviewer, timezone.now(), note[:500]
    invoice.save()
    from apps.notifications.services import notify_workspace

    notify_workspace(invoice.workspace, kind="billing",
                     title=L(f"Payment {invoice.number} was not confirmed", f"Оплата {invoice.number} не подтверждена"),
                     body=L(note or "Please contact support.", note or "Пожалуйста, свяжитесь с поддержкой."),
                     data={"invoice_id": str(invoice.pk)})
    return invoice


def upload_receipt(invoice: Invoice, upload) -> Invoice:
    if invoice.status not in (Invoice.Status.PENDING, Invoice.Status.UNDER_REVIEW, Invoice.Status.REJECTED):
        raise AppError("payments.invalid_state")
    name = (upload.name or "").lower()
    if not name.endswith(RECEIPT_TYPES) or upload.size > settings.PAYMENT_RECEIPT_MAX_MB * 1024 * 1024:
        raise AppError("payments.receipt_invalid", field="receipt", mb=settings.PAYMENT_RECEIPT_MAX_MB)
    invoice.receipt.save(upload.name, upload, save=False)
    invoice.status = Invoice.Status.UNDER_REVIEW
    invoice.receipt_uploaded_at = timezone.now()
    invoice.save()
    from django.core.mail import send_mail

    send_mail(f"[BotDelus] Receipt uploaded: {invoice.number}",
              f"Workspace: {invoice.workspace.name}\nPlan: {invoice.plan.code} × {invoice.months}\n"
              f"Amount: {invoice.amount} {invoice.currency}\nReview: /api/v1/staff/invoices/{invoice.pk}/review/",
              settings.DEFAULT_FROM_EMAIL, [settings.SUPPORT_EMAIL], fail_silently=True)
    transaction.on_commit(lambda: _send_receipt_to_telegram(invoice.pk))
    return invoice


def _send_receipt_to_telegram(invoice_id) -> None:
    from apps.wallet import telegram_review

    if not telegram_review.configured():
        return
    invoice = Invoice.objects.select_related("workspace", "plan").filter(pk=invoice_id).first()
    if invoice is None or not invoice.receipt:
        return
    try:
        telegram_review.send_invoice_for_review(invoice)
    except Exception:  # the invoice stays "under review" and is visible to staff in the admin
        logger.exception("Could not send invoice %s receipt to Telegram", invoice_id)


def verify_stripe_signature(payload: bytes, header: str, secret: str, tolerance: int = 300) -> bool:
    if not secret or not header:
        return False
    timestamp, signatures = None, []
    for part in header.split(","):
        key, _, value = part.strip().partition("=")
        if key == "t":
            timestamp = value
        elif key == "v1":
            signatures.append(value)
    if not timestamp or not timestamp.isdigit() or abs(time.time() - int(timestamp)) > tolerance:
        return False
    expected = hmac.new(secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, sig) for sig in signatures)


def handle_stripe_event(event: dict) -> bool:
    if event.get("type") not in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        return False
    session = (event.get("data") or {}).get("object") or {}
    if session.get("payment_status") != "paid":
        return False
    invoice_id = (session.get("metadata") or {}).get("invoice_id") or session.get("client_reference_id")
    invoice = Invoice.objects.filter(pk=invoice_id, provider=Invoice.Provider.STRIPE).first() if invoice_id else None
    if invoice is None:
        return False
    mark_paid(invoice, reference=session.get("payment_intent") or session.get("id", ""))
    return True
