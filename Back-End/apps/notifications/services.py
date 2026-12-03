"""Transactional e-mail (branded BotDelus templates, EN/RU) and in-app notifications."""
from __future__ import annotations

import logging
import uuid
from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from apps.common.i18n import localized, normalize_language
from apps.common.request_info import client_ip

from . import copy
from .models import EmailLog, Notification

logger = logging.getLogger("botdelus.email")


def _fmt(values: dict, **params) -> dict:
    out = {}
    for key, value in values.items():
        if isinstance(value, str):
            try:
                out[key] = value.format(**params)
            except (KeyError, IndexError):
                out[key] = value
        else:
            out[key] = value
    return out


def _brand() -> dict:
    return {
        "name": settings.APP_NAME,
        "url": settings.FRONTEND_URL,
        "support": settings.SUPPORT_EMAIL,
        "year": timezone.now().year,
    }


def render_email(template: str, language: str, *, to_email: str, name: str = "", t: dict, extra: dict | None = None):
    language = normalize_language(language)
    common = _fmt(copy.COMMON[language], name=name, email=to_email)
    context = {
        "lang": language,
        "brand": _brand(),
        "c": common,
        "t": t,
        "subject": t["subject"],
        "preheader": t.get("preheader", ""),
        "greeting": common["greeting"] if name else common["greeting_anon"],
        **(extra or {}),
    }
    html = render_to_string(f"emails/{template}.html", context)
    text = render_to_string(f"emails/{template}.txt", context)
    return t["subject"], html, text


def _send_now(log_id: int, to_email: str, subject: str, html: str, text: str):
    message = EmailMultiAlternatives(
        subject=subject,
        body=text,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[to_email],
        headers={"X-Entity-Ref-ID": uuid.uuid4().hex, "X-Mailer": "BotDelus"},
    )
    message.attach_alternative(html, "text/html")
    try:
        message.send(fail_silently=False)
    except Exception as exc:
        EmailLog.objects.filter(pk=log_id).update(status=EmailLog.Status.FAILED, error=str(exc)[:2000])
        raise
    EmailLog.objects.filter(pk=log_id).update(status=EmailLog.Status.SENT, sent_at=timezone.now())


def deliver(*, to_email: str, template: str, subject: str, html: str, text: str, language: str,
            purpose: str = "", user=None, asynchronous: bool | None = None, fail_silently: bool = False) -> EmailLog:
    log = EmailLog.objects.create(
        to_email=to_email, subject=subject[:255], template=template, purpose=purpose, language=language,
        provider=settings.EMAIL_PROVIDER, user=user if getattr(user, "pk", None) else None,
    )
    use_async = settings.EMAIL_ASYNC if asynchronous is None else asynchronous
    try:
        if use_async:
            from .tasks import send_email_task

            send_email_task.delay(log.pk, to_email, subject, html, text)
        else:
            _send_now(log.pk, to_email, subject, html, text)
    except Exception:
        logger.exception("E-mail '%s' to %s failed", template, to_email)
        if not fail_silently:
            raise
    return log


# --------------------------------------------------------------------------- concrete e-mails
def send_otp_email(*, email: str, code: str, purpose: str, language: str = "en", user=None, request=None):
    language = normalize_language(language)
    t = _fmt({**copy.OTP_COMMON[language], **copy.OTP[purpose][language]}, code=code,
             minutes=settings.OTP_TTL_MINUTES)
    name = getattr(user, "first_name", "") if user else ""
    qs = urlencode({"email": email, "code": code})
    if purpose == "verify_email":
        cta_url = f"{settings.FRONTEND_URL}/auth/verify?{qs}"
    elif purpose == "reset_password":
        cta_url = f"{settings.FRONTEND_URL}/auth/forgot-password?{qs}"
    else:
        cta_url = f"{settings.FRONTEND_URL}/settings"
    subject, html, text = render_email(
        "otp", language, to_email=email, name=name, t=t,
        extra={"code": code, "digits": list(code), "cta_url": cta_url, "request_ip": client_ip(request),
               "request_time": timezone.localtime().strftime("%d.%m.%Y %H:%M")},
    )
    # OTP is sent synchronously so the user immediately learns about delivery problems.
    return deliver(to_email=email, template="otp", subject=subject, html=html, text=text, language=language,
                   purpose=purpose, user=user, asynchronous=False)


def send_welcome_email(user):
    language = normalize_language(user.language)
    t = _fmt(copy.WELCOME[language], name=user.display_name)
    subject, html, text = render_email("welcome", language, to_email=user.email, name=user.display_name, t=t,
                                       extra={"cta_url": f"{settings.FRONTEND_URL}/dashboard"})
    return deliver(to_email=user.email, template="welcome", subject=subject, html=html, text=text,
                   language=language, purpose="welcome", user=user, fail_silently=True)


def send_wallet_topup_email(topup, *, approved: bool):
    user = topup.wallet.user
    language = normalize_language(user.language)
    params = {"amount": topup.amount, "currency": settings.WALLET_CURRENCY, "number": topup.number,
              "balance": topup.wallet.balance}
    t = _fmt((copy.WALLET_APPROVED if approved else copy.WALLET_REJECTED)[language], **params)
    t["rows"] = [(label, value.format(**params)) for label, value in t["rows"]]
    template = "wallet_topup"
    subject, html, text = render_email(template, language, to_email=user.email, name=user.display_name, t=t, extra={
        "cta_url": f"{settings.FRONTEND_URL}/wallet", "approved": approved, "reason": topup.reject_reason,
    })
    return deliver(to_email=user.email, template=template, subject=subject, html=html, text=text, language=language,
                   purpose="wallet", user=user, fail_silently=True)


def send_password_changed_email(user, request=None):
    language = normalize_language(user.language)
    t = _fmt(copy.PASSWORD_CHANGED[language], email=user.email)
    subject, html, text = render_email(
        "password_changed", language, to_email=user.email, name=user.display_name, t=t,
        extra={"cta_url": f"{settings.FRONTEND_URL}/auth/forgot-password", "request_ip": client_ip(request),
               "request_time": timezone.localtime().strftime("%d.%m.%Y %H:%M")},
    )
    return deliver(to_email=user.email, template="password_changed", subject=subject, html=html, text=text,
                   language=language, purpose="password_changed", user=user, fail_silently=True)


def send_invitation_email(invitation, language: str = "en"):
    language = normalize_language(language)
    inviter = invitation.invited_by.display_name if invitation.invited_by else "BotDelus"
    days = max(1, (invitation.expires_at - timezone.now()).days)
    t = _fmt(copy.INVITATION[language], inviter=inviter, workspace=invitation.workspace.name,
             role=localized(copy.ROLE_NAMES.get(invitation.role, {}), language), days=days)
    subject, html, text = render_email(
        "invitation", language, to_email=invitation.email, t=t,
        extra={"cta_url": f"{settings.FRONTEND_URL}/invitations/{invitation.token}"},
    )
    return deliver(to_email=invitation.email, template="invitation", subject=subject, html=html, text=text,
                   language=language, purpose="invitation", fail_silently=True)


def send_lead_email(user, bot, lead):
    language = normalize_language(user.language)
    t = _fmt(copy.LEAD[language], bot=bot.name)
    rows = [(str(k).replace("_", " ").capitalize(), str(v)[:500]) for k, v in (lead.data or {}).items()]
    subject, html, text = render_email(
        "lead", language, to_email=user.email, name=user.display_name, t=t,
        extra={"rows": rows, "cta_url": f"{settings.FRONTEND_URL}/bots/{bot.pk}/audience?tab=leads"},
    )
    return deliver(to_email=user.email, template="lead", subject=subject, html=html, text=text,
                   language=language, purpose="lead", user=user, fail_silently=True)


# --------------------------------------------------------------------------- in-app notifications
def notify(user, *, kind: str, title: dict, body: dict | None = None, workspace=None, data: dict | None = None):
    return Notification.objects.create(user=user, workspace=workspace, kind=kind, title=title, body=body or {},
                                       data=data or {})


def notify_workspace(workspace, *, kind: str, title: dict, body: dict | None = None, data: dict | None = None,
                     roles=("owner", "admin")):
    from apps.workspaces.models import Membership

    users = [m.user for m in Membership.objects.select_related("user").filter(workspace=workspace, role__in=roles)]
    Notification.objects.bulk_create(
        [Notification(user=u, workspace=workspace, kind=kind, title=title, body=body or {}, data=data or {})
         for u in users]
    )
    return users
