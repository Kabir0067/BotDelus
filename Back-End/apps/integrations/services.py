from __future__ import annotations

import logging
import secrets as pysecrets

from django.db import transaction
from django.utils import timezone

from apps.common.exceptions import AppError
from apps.common.net import validate_public_url

from . import connectors
from .models import EVENTS, Integration, IntegrationDelivery

logger = logging.getLogger("botdelus.integrations")

SAMPLE = {
    "contact": {"id": "00000000-0000-0000-0000-000000000000", "name": "Test Client", "phone": "+992900000000",
                "email": "client@example.com", "channel": "telegram", "tags": ["test"]},
    "lead": {"id": "00000000-0000-0000-0000-000000000001", "title": "Test lead from BotDelus", "status": "new",
             "data": {"name": "Test Client", "phone": "+992900000000", "comment": "This is a test"}},
}


def emit_event(bot, event: str, payload: dict):
    if event not in EVENTS:
        return
    integrations = [i for i in Integration.objects.filter(workspace_id=bot.workspace_id, is_active=True)
                    if i.accepts(event, bot.pk)]
    if not integrations:
        return
    full = {"bot": {"id": str(bot.pk), "name": bot.name}, "workspace_id": str(bot.workspace_id),
            "occurred_at": timezone.now().isoformat(), **payload}
    from .tasks import deliver_event

    for integration in integrations:
        transaction.on_commit(lambda i=integration: deliver_event.delay(str(i.pk), event, full))


def deliver(integration: Integration, event: str, payload: dict, attempt: int = 1) -> IntegrationDelivery:
    sender = connectors.SENDERS[integration.kind]
    try:
        code = sender(integration, event, payload)
        status, error = IntegrationDelivery.Status.SUCCESS, ""
    except connectors.ConnectorError as exc:
        code, status, error = exc.status, IntegrationDelivery.Status.FAILED, exc.message
    except AppError as exc:
        code, status, error = None, IntegrationDelivery.Status.FAILED, exc.key
    except Exception as exc:  # noqa: BLE001 - network / library errors are reported to the user
        code, status, error = None, IntegrationDelivery.Status.FAILED, f"{exc.__class__.__name__}: {exc}"[:400]
    fields = {"last_status": status, "last_error": error}
    if status == IntegrationDelivery.Status.SUCCESS:
        fields["last_success_at"] = timezone.now()
    Integration.objects.filter(pk=integration.pk).update(**fields)
    return IntegrationDelivery.objects.create(integration=integration, event=event, status=status, response_code=code,
                                              error=error, payload=payload, attempts=attempt)


def prepare(kind: str, config: dict, secrets: dict, existing: Integration | None = None) -> tuple[dict, dict]:
    """Validate and normalise integration settings."""
    config, secrets = dict(config or {}), dict(secrets or {})
    old = existing.get_secrets() if existing else {}
    merged = {**old, **{k: v for k, v in secrets.items() if v}}
    if kind == "webhook":
        config["url"] = validate_public_url(config.get("url", ""), https_only=False)
        merged.setdefault("signing_secret", pysecrets.token_urlsafe(32))
    elif kind == "bitrix24":
        if not merged.get("webhook_url"):
            raise AppError("integrations.invalid_config", detail="webhook_url", field="secrets")
        merged["webhook_url"] = validate_public_url(merged["webhook_url"], https_only=True)
    elif kind == "amocrm":
        import re

        if not re.fullmatch(r"[a-z0-9-]{2,64}", str(config.get("subdomain", ""))) or not merged.get("access_token"):
            raise AppError("integrations.invalid_config", detail="subdomain, access_token", field="config")
        config["domain"] = config.get("domain") if config.get("domain") in ("amocrm.ru", "kommo.com", "amocrm.com") \
            else "amocrm.ru"
    elif kind == "google_sheets":
        if not config.get("spreadsheet_id"):
            raise AppError("integrations.invalid_config", detail="spreadsheet_id", field="config")
        account = merged.get("service_account")
        if isinstance(account, str) and account.strip():
            import json

            try:
                account = json.loads(account)
            except ValueError as exc:
                raise AppError("integrations.service_account_invalid", field="secrets") from exc
        if account and not (isinstance(account, dict) and account.get("client_email") and account.get("private_key")):
            raise AppError("integrations.service_account_invalid", field="secrets")
        if account:
            merged["service_account"] = account
        if not merged.get("service_account") and not merged.get("refresh_token"):
            raise AppError("integrations.invalid_config", detail="service_account or Google connection",
                           field="secrets")
    return config, merged


def public_info(integration: Integration) -> dict:
    secrets = integration.get_secrets()
    info = {"connected": bool(secrets)}
    if integration.kind == "webhook":
        info["signing_secret"] = secrets.get("signing_secret", "")
    if integration.kind == "google_sheets":
        account = secrets.get("service_account") or {}
        info["service_account_email"] = account.get("client_email", "")
        info["auth"] = "service_account" if account else "google_oauth" if secrets.get("refresh_token") else ""
    return info
