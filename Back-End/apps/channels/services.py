"""Connect WhatsApp / Instagram to a bot and run conversations through the shared engine."""
from __future__ import annotations

import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.billing.services import require_feature
from apps.common.exceptions import AppError
from apps.common.messages import t

from . import meta
from .models import ChannelConnection

logger = logging.getLogger("botdelus.channels")


def webhook_url(connection: ChannelConnection) -> str:
    return f"{settings.TELEGRAM_WEBHOOK_BASE_URL or settings.BACKEND_URL}/webhooks/meta/{connection.pk}/"


def connect(bot, *, kind: str, external_id: str, access_token: str, app_secret: str, user=None) -> ChannelConnection:
    require_feature(bot.workspace, kind)
    try:
        info = meta.account_info(kind, external_id, access_token)
    except meta.MetaError as exc:
        raise AppError("channels.verification_failed", 400, detail=exc.message) from exc
    external_id = info.get("account_id") or external_id
    if ChannelConnection.objects.filter(kind=kind, external_id=external_id, is_active=True).exclude(bot=bot).exists():
        raise AppError("channels.already_connected", 409)
    ChannelConnection.objects.filter(bot=bot, kind=kind, is_active=True).update(is_active=False)
    connection = ChannelConnection(bot=bot, kind=kind, external_id=external_id,
                                   display_name=info.get("display_name", "")[:120])
    connection.set_access_token(access_token)
    connection.set_app_secret(app_secret)
    try:
        with transaction.atomic():
            connection.save()
    except IntegrityError as exc:
        raise AppError("channels.already_connected", 409) from exc
    from apps.workspaces.services import audit

    audit(bot.workspace, user, f"channel.{kind}_connected", connection)
    return connection


def connection_for(bot, kind: str) -> ChannelConnection | None:
    return ChannelConnection.objects.filter(bot=bot, kind=kind, is_active=True).first()


def send_outs(bot, contact, outs):
    from apps.runtime.delivery import DeliveryError

    connection = connection_for(bot, contact.channel)
    if connection is None:
        raise DeliveryError(f"{contact.channel}_not_connected")
    menu = t("runtime.choose_option", bot.resolved_language(contact.language_code))[:20]
    for out in outs:
        try:
            meta.send(connection, contact.external_id, out, menu_label=menu)
        except meta.MetaError as exc:
            ChannelConnection.objects.filter(pk=connection.pk).update(last_error=exc.message)
            raise DeliveryError(exc.message, blocked=exc.status == 403) from exc


def process_event(connection_id: str, payload: dict):
    from apps.runtime.channels import allow_message
    from apps.runtime.engine import Incoming
    from apps.runtime.models import ProcessedEvent
    from apps.runtime.services import (
        attachment_dict, get_conversation, get_or_create_contact, process_incoming, save_attachment,
    )

    connection = ChannelConnection.objects.select_related("bot__workspace", "bot__published_version").filter(
        pk=connection_id, is_active=True).first()
    if connection is None:
        return
    bot = connection.bot
    if bot.deleted_at or not bot.is_live:
        return
    events = meta.parse_whatsapp(payload) if connection.kind == "whatsapp" else meta.parse_instagram(payload)
    ChannelConnection.objects.filter(pk=connection.pk).update(last_event_at=timezone.now())
    for event in events:
        if event["id"]:
            try:
                with transaction.atomic():
                    ProcessedEvent.objects.create(bot=bot, key=f"{connection.kind}:{event['id']}"[:190])
            except IntegrityError:
                continue
        if not allow_message(bot):
            return
        name = event.get("name") or ""
        contact, new_contact = get_or_create_contact(bot, connection.kind, event["from"],
                                                     {"first_name": name.split(" ")[0], "last_name": " ".join(name.split(" ")[1:])})
        conversation, new_conversation = get_conversation(bot, contact, connection.kind)
        attachment = None
        if event.get("attachment"):
            raw = event["attachment"]
            data = {k: raw[k] for k in ("latitude", "longitude", "phone_number") if raw.get(k) is not None}
            stored = save_attachment(bot, contact, connection.kind, kind=raw["type"] if raw["type"] in (
                "photo", "document", "voice", "audio", "video", "location", "contact", "sticker") else "other",
                external_id=raw.get("external_id", ""), file_name=raw.get("file_name", ""),
                mime_type=raw.get("mime_type", ""), data=data)
            attachment = attachment_dict(stored)
        text = event.get("text") or ""
        if not text and attachment and attachment.get("type") == "contact":
            text = attachment.get("phone_number", "")
        kind = "button" if event.get("button") else ("command" if text.startswith("/") else "text" if text else "media")
        incoming = Incoming(kind=kind, text=text, button=event.get("button", ""), attachment=attachment)
        language = bot.resolved_language(contact.language_code)
        outs, _ = process_incoming(bot, channel=connection.kind, contact=contact, conversation=conversation,
                                   incoming=incoming, graph=bot.published_version.graph, language=language,
                                   new_contact=new_contact, new_conversation=new_conversation)
        try:
            send_outs(bot, contact, outs)
        except Exception as exc:  # noqa: BLE001 - log, never fail the webhook
            from apps.runtime.services import log_event

            log_event(bot, f"{connection.kind}_send_failed", str(exc)[:500], "error")
