"""Authentication use-cases (kept out of views so they are easy to test and reuse)."""
from __future__ import annotations

import logging

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.common.exceptions import AppError
from apps.common.i18n import normalize_language
from apps.common.request_info import client_ip, user_agent

from . import otp as otp_service
from .models import AuthEvent, EmailOTP, User
from .tokens import make_reset_token, read_reset_token, tokens_for_user

logger = logging.getLogger("botdelus.accounts")


# --------------------------------------------------------------------------- helpers
def record_event(event: str, *, user=None, email: str = "", request=None, success: bool = True, **metadata):
    try:
        AuthEvent.objects.create(
            user=user if getattr(user, "pk", None) else None,
            email=(email or getattr(user, "email", "") or "")[:254],
            event=event,
            success=success,
            ip=client_ip(request),
            user_agent=user_agent(request),
            metadata=metadata,
        )
    except Exception:  # pragma: no cover - journaling must never break auth
        logger.exception("Could not record auth event %s", event)


def check_password_strength(password: str, user=None, field: str = "password"):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({field: list(exc.messages)}) from exc


def auth_payload(user, *, is_new_user: bool = False) -> dict:
    from apps.workspaces.services import ensure_personal_workspace

    workspace = ensure_personal_workspace(user)
    return {
        "user": user,
        "tokens": tokens_for_user(user),
        "workspace": workspace,
        "is_new_user": is_new_user,
    }


def get_active_user(email: str) -> User | None:
    return User.objects.filter(email__iexact=(email or "").strip(), is_active=True, deleted_at__isnull=True).first()


# --------------------------------------------------------------------------- OTP mail
def send_code(*, email: str, purpose: str, user=None, request=None, language: str = "en", metadata=None) -> EmailOTP:
    from apps.notifications.services import send_otp_email

    otp, code = otp_service.issue_otp(email=email, purpose=purpose, user=user, request=request, metadata=metadata)
    try:
        send_otp_email(email=email, code=code, purpose=purpose, language=language, user=user)
    except Exception as exc:
        logger.exception("OTP e-mail delivery failed for %s", email)
        otp.delete()
        raise AppError("email.delivery_failed", 503) from exc
    record_event(AuthEvent.Event.OTP_SENT, user=user, email=email, request=request, purpose=purpose)
    return otp


# --------------------------------------------------------------------------- registration
@transaction.atomic
def register(*, email: str, password: str, first_name: str = "", last_name: str = "", language: str = "en",
             marketing_opt_in: bool = False, request=None, referral_code: str = "") -> tuple[User, bool]:
    """Create the account (or refresh an abandoned unverified one). Returns (user, verification_sent)."""
    email = email.strip().lower()
    language = normalize_language(language)
    user = User.objects.select_for_update().filter(email__iexact=email).first()
    if user and (user.email_verified or user.google_sub or user.deleted_at):
        raise AppError("auth.email_taken", 409, field="email")
    probe = user or User(email=email, first_name=first_name, last_name=last_name)
    check_password_strength(password, probe)
    if user is None:
        user = User.objects.create_user(
            email=email, password=password, first_name=first_name, last_name=last_name,
            language=language, marketing_opt_in=marketing_opt_in,
        )
    else:
        user.first_name, user.last_name, user.language = first_name, last_name, language
        user.marketing_opt_in = marketing_opt_in
        user.set_password(password)
        user.password_changed_at = timezone.now()
        user.save()
    record_event(AuthEvent.Event.REGISTER, user=user, request=request)
    from apps.wallet.services import attach_referral, reward_referral

    attach_referral(user, referral_code)

    if not settings.REQUIRE_EMAIL_VERIFICATION:
        user.mark_email_verified()
        reward_referral(user)
        return user, False
    try:
        send_code(email=email, purpose=EmailOTP.Purpose.VERIFY_EMAIL, user=user, request=request, language=language)
    except AppError as exc:
        if exc.key != "otp.cooldown":  # a code was sent moments ago — still valid
            raise
    return user, True


def verify_email(*, email: str, code: str, request=None) -> User:
    user = User.objects.filter(email__iexact=email.strip(), deleted_at__isnull=True).first()
    if user is None:
        raise AppError("otp.invalid", field="code")
    if user.email_verified:
        raise AppError("auth.already_verified")
    otp_service.verify_otp(email=user.email, purpose=EmailOTP.Purpose.VERIFY_EMAIL, code=code)
    user.mark_email_verified()
    record_event(AuthEvent.Event.EMAIL_VERIFIED, user=user, request=request)
    from apps.wallet.services import reward_referral

    reward_referral(user)  # the inviter is paid only for real, verified people
    from apps.notifications.services import send_welcome_email

    send_welcome_email(user)
    return user


def resend_code(*, email: str, purpose: str, request=None, language: str = "en") -> dict:
    email = email.strip().lower()
    user = get_active_user(email)
    if purpose == EmailOTP.Purpose.VERIFY_EMAIL:
        if user is None:
            return otp_service.otp_meta(email, purpose)  # do not reveal unknown accounts
        if user.email_verified:
            raise AppError("auth.already_verified")
        send_code(email=email, purpose=purpose, user=user, request=request, language=user.language or language)
    elif purpose == EmailOTP.Purpose.RESET_PASSWORD:
        if user is not None:
            send_code(email=email, purpose=purpose, user=user, request=request, language=user.language or language)
    else:
        raise AppError("otp.invalid_purpose", field="purpose")
    return otp_service.otp_meta(email, purpose)


# --------------------------------------------------------------------------- login
def _lock_key(email: str) -> str:
    return f"auth:failed:{email.lower()}"


def login(*, email: str, password: str, request=None, language: str = "en") -> User:
    email = email.strip().lower()
    failures = cache.get(_lock_key(email), 0)
    if failures >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
        raise AppError("auth.account_locked", 429, minutes=settings.LOGIN_LOCKOUT_MINUTES)
    user = get_active_user(email)
    if user is None or not user.has_usable_password() or not user.check_password(password):
        cache.set(_lock_key(email), failures + 1, settings.LOGIN_LOCKOUT_MINUTES * 60)
        record_event(AuthEvent.Event.LOGIN_FAILED, user=user, email=email, request=request, success=False)
        if user is not None and not user.has_usable_password() and user.google_sub:
            raise AppError("auth.use_google", 400)
        raise AppError("auth.invalid_credentials", 401)
    cache.delete(_lock_key(email))
    if settings.REQUIRE_EMAIL_VERIFICATION and not user.email_verified:
        try:
            send_code(email=email, purpose=EmailOTP.Purpose.VERIFY_EMAIL, user=user, request=request,
                      language=user.language or language)
        except AppError:
            pass
        raise AppError("auth.email_not_verified", 403, extra={"verification_required": True, "email": email})
    User.objects.filter(pk=user.pk).update(last_login=timezone.now())
    record_event(AuthEvent.Event.LOGIN, user=user, request=request)
    return user


@transaction.atomic
def google_login(profile, *, language: str = "en", request=None, referral_code: str = "") -> tuple[User, bool]:
    user = User.objects.select_for_update().filter(google_sub=profile.sub).first()
    created = False
    if user is None:
        user = User.objects.select_for_update().filter(email__iexact=profile.email).first()
        if user is not None:
            if user.google_sub and user.google_sub != profile.sub:
                raise AppError("google.account_conflict", 409)
            if user.deleted_at or not user.is_active:
                raise AppError("auth.account_disabled", 403)
            if not user.email_verified:
                # Someone may have pre-registered this address without proving ownership:
                # Google just proved it, so drop the unverified password.
                user.set_unusable_password()
                user.token_version += 1
            user.google_sub = profile.sub
            if not user.avatar_url and profile.picture:
                user.avatar_url = profile.picture
            if not user.first_name and profile.given_name:
                user.first_name, user.last_name = profile.given_name, profile.family_name
            user.save()
            user.mark_email_verified()
        else:
            from apps.common.i18n import language_from_locale

            user = User.objects.create_user(
                email=profile.email,
                password=None,
                first_name=profile.given_name,
                last_name=profile.family_name,
                avatar_url=profile.picture,
                google_sub=profile.sub,
                email_verified=True,
                email_verified_at=timezone.now(),
                language=normalize_language(language) if language else language_from_locale(profile.locale),
            )
            created = True
    if user.deleted_at or not user.is_active:
        raise AppError("auth.account_disabled", 403)
    User.objects.filter(pk=user.pk).update(last_login=timezone.now())
    record_event(AuthEvent.Event.GOOGLE_LOGIN, user=user, request=request, new_user=created)
    if created:
        from apps.notifications.services import send_welcome_email
        from apps.wallet.services import attach_referral, reward_referral

        attach_referral(user, referral_code)
        reward_referral(user)  # Google already proved the e-mail
        transaction.on_commit(lambda: send_welcome_email(user))
    return user, created


# --------------------------------------------------------------------------- tokens
def refresh_tokens(raw_refresh: str) -> dict:
    try:
        refresh = RefreshToken(raw_refresh)
    except TokenError as exc:
        raise AppError("auth.refresh_invalid", 401) from exc
    user = User.objects.filter(pk=refresh.get("user_id"), is_active=True, deleted_at__isnull=True).first()
    if user is None or int(refresh.get("ver", 0)) != user.token_version:
        raise AppError("auth.refresh_invalid", 401)
    try:
        refresh.blacklist()
    except AttributeError:  # pragma: no cover
        pass
    return tokens_for_user(user)


def logout(raw_refresh: str, *, user=None, request=None):
    try:
        RefreshToken(raw_refresh).blacklist()
    except TokenError:
        pass
    record_event(AuthEvent.Event.LOGOUT, user=user, request=request)


def revoke_all_sessions(user):
    user.bump_token_version()
    for token in OutstandingToken.objects.filter(user=user, expires_at__gt=timezone.now()):
        BlacklistedToken.objects.get_or_create(token=token)


def logout_all(user, request=None):
    revoke_all_sessions(user)
    record_event(AuthEvent.Event.LOGOUT_ALL, user=user, request=request)


# --------------------------------------------------------------------------- passwords
def forgot_password(*, email: str, request=None, language: str = "en") -> dict:
    email = email.strip().lower()
    user = get_active_user(email)
    if user is not None:
        send_code(email=email, purpose=EmailOTP.Purpose.RESET_PASSWORD, user=user, request=request,
                  language=user.language or language)
    return otp_service.otp_meta(email, EmailOTP.Purpose.RESET_PASSWORD)


def verify_reset_code(*, email: str, code: str) -> str:
    user = get_active_user(email)
    if user is None:
        raise AppError("otp.invalid", field="code")
    otp_service.verify_otp(email=user.email, purpose=EmailOTP.Purpose.RESET_PASSWORD, code=code)
    return make_reset_token(user)


@transaction.atomic
def reset_password(*, email: str, new_password: str, code: str = "", reset_token: str = "", request=None) -> User:
    user = get_active_user(email)
    if user is None:
        raise AppError("otp.invalid", field="code")
    if reset_token:
        data = read_reset_token(reset_token)
        if not data or data.get("uid") != str(user.pk) or data.get("ver") != user.token_version:
            raise AppError("auth.reset_token_invalid", field="reset_token")
    elif code:
        otp_service.verify_otp(email=user.email, purpose=EmailOTP.Purpose.RESET_PASSWORD, code=code)
    else:
        raise AppError("auth.reset_token_invalid", field="code")
    check_password_strength(new_password, user, field="new_password")
    user.set_password(new_password)
    user.password_changed_at = timezone.now()
    user.mark_email_verified()
    user.save()
    revoke_all_sessions(user)
    cache.delete(_lock_key(user.email))
    record_event(AuthEvent.Event.PASSWORD_RESET, user=user, request=request)
    from apps.notifications.services import send_password_changed_email

    transaction.on_commit(lambda: send_password_changed_email(user, request=request))
    return user


@transaction.atomic
def change_password(user, *, current_password: str, new_password: str, request=None) -> dict:
    if user.has_usable_password():
        if not current_password or not user.check_password(current_password):
            raise AppError("auth.wrong_password", field="current_password")
        if current_password == new_password:
            raise AppError("auth.same_password", field="new_password")
    check_password_strength(new_password, user, field="new_password")
    user.set_password(new_password)
    user.password_changed_at = timezone.now()
    user.save()
    revoke_all_sessions(user)
    record_event(AuthEvent.Event.PASSWORD_CHANGED, user=user, request=request)
    from apps.notifications.services import send_password_changed_email

    transaction.on_commit(lambda: send_password_changed_email(user, request=request))
    return tokens_for_user(user)


# --------------------------------------------------------------------------- e-mail change & deletion
def request_email_change(user, *, new_email: str, password: str, request=None, language: str = "en") -> dict:
    new_email = new_email.strip().lower()
    if user.has_usable_password() and not user.check_password(password or ""):
        raise AppError("auth.wrong_password", field="password")
    if new_email == user.email:
        raise AppError("auth.same_email", field="new_email")
    if User.objects.filter(email__iexact=new_email).exists():
        raise AppError("auth.email_taken", 409, field="new_email")
    send_code(email=new_email, purpose=EmailOTP.Purpose.CHANGE_EMAIL, user=user, request=request,
              language=user.language or language, metadata={"user_id": str(user.pk)})
    return otp_service.otp_meta(new_email, EmailOTP.Purpose.CHANGE_EMAIL)


@transaction.atomic
def confirm_email_change(user, *, new_email: str, code: str, request=None) -> dict:
    new_email = new_email.strip().lower()
    otp = otp_service.verify_otp(email=new_email, purpose=EmailOTP.Purpose.CHANGE_EMAIL, code=code)
    if otp.metadata.get("user_id") != str(user.pk):
        raise AppError("otp.invalid", field="code")
    if User.objects.filter(email__iexact=new_email).exclude(pk=user.pk).exists():
        raise AppError("auth.email_taken", 409, field="new_email")
    old_email = user.email
    user.email = new_email
    user.google_sub = None if user.has_usable_password() else user.google_sub
    user.save()
    user.mark_email_verified()
    revoke_all_sessions(user)
    record_event(AuthEvent.Event.EMAIL_CHANGED, user=user, request=request, old_email=old_email)
    return tokens_for_user(user)


@transaction.atomic
def delete_account(user, *, password: str = "", request=None):
    if user.has_usable_password() and not user.check_password(password or ""):
        raise AppError("auth.wrong_password", field="password")
    record_event(AuthEvent.Event.ACCOUNT_DELETED, user=user, request=request)
    revoke_all_sessions(user)
    user.is_active = False
    user.deleted_at = timezone.now()
    user.email = f"deleted+{user.pk.hex}@deleted.botdelus"
    user.google_sub = None
    user.set_unusable_password()
    user.save()
    from apps.workspaces.models import Workspace

    Workspace.objects.filter(owner=user, deleted_at__isnull=True).update(deleted_at=timezone.now(), is_active=False)
