"""E-mail one-time codes: issuing with cooldown/hourly caps, constant-time verification."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db.models import F
from django.utils import timezone

from apps.common.exceptions import AppError
from apps.common.request_info import client_ip, user_agent

from .models import EmailOTP


def _hash(otp_id, code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), f"{otp_id}:{code}".encode(), hashlib.sha256).hexdigest()


def generate_code(length: int | None = None) -> str:
    length = length or settings.OTP_LENGTH
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def resend_wait_seconds(email: str, purpose: str) -> int:
    last = EmailOTP.objects.filter(email=email.lower(), purpose=purpose).order_by("-created_at").first()
    if not last:
        return 0
    elapsed = (timezone.now() - last.created_at).total_seconds()
    return max(0, int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed))


def issue_otp(*, email: str, purpose: str, user=None, request=None, metadata: dict | None = None):
    """Create a fresh code (invalidating older ones). Returns (otp, plain_code)."""
    email = email.strip().lower()
    wait = resend_wait_seconds(email, purpose)
    if wait > 0:
        raise AppError("otp.cooldown", 429, seconds=wait, extra={"retry_after": wait})
    hour_ago = timezone.now() - timedelta(hours=1)
    if EmailOTP.objects.filter(email=email, created_at__gte=hour_ago).count() >= settings.OTP_MAX_PER_HOUR:
        raise AppError("otp.too_many", 429, extra={"retry_after": 3600})

    now = timezone.now()
    EmailOTP.objects.filter(email=email, purpose=purpose, consumed_at__isnull=True).update(consumed_at=now)
    code = generate_code()
    otp = EmailOTP(
        user=user,
        email=email,
        purpose=purpose,
        expires_at=now + timedelta(minutes=settings.OTP_TTL_MINUTES),
        max_attempts=settings.OTP_MAX_ATTEMPTS,
        ip=client_ip(request),
        user_agent=user_agent(request),
        metadata=metadata or {},
    )
    otp.code_hash = _hash(otp.id, code)
    otp.save()
    return otp, code


def verify_otp(*, email: str, purpose: str, code: str, consume: bool = True) -> EmailOTP:
    email = (email or "").strip().lower()
    code = "".join(ch for ch in str(code or "") if ch.isdigit())
    otp = (
        EmailOTP.objects.filter(email=email, purpose=purpose, consumed_at__isnull=True)
        .order_by("-created_at")
        .first()
    )
    if otp is None:
        raise AppError("otp.invalid", field="code")
    if otp.is_expired:
        raise AppError("otp.expired", field="code")
    if otp.attempts >= otp.max_attempts:
        raise AppError("otp.attempts_exceeded", field="code")
    if not hmac.compare_digest(otp.code_hash, _hash(otp.id, code)):
        EmailOTP.objects.filter(pk=otp.pk).update(attempts=F("attempts") + 1)
        remaining = max(0, otp.max_attempts - otp.attempts - 1)
        if remaining == 0:
            raise AppError("otp.attempts_exceeded", field="code")
        raise AppError("otp.incorrect", field="code", remaining=remaining, extra={"attempts_left": remaining})
    if consume:
        updated = EmailOTP.objects.filter(pk=otp.pk, consumed_at__isnull=True).update(consumed_at=timezone.now())
        if not updated:
            raise AppError("otp.invalid", field="code")
    return otp


def otp_meta(email: str, purpose: str) -> dict:
    return {
        "email": email,
        "expires_in": settings.OTP_TTL_MINUTES * 60,
        "resend_in": resend_wait_seconds(email, purpose),
        "code_length": settings.OTP_LENGTH,
    }
