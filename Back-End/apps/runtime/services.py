"""Runtime orchestration shared by every channel: contacts, conversations, messages, analytics, events."""
from __future__ import annotations

import logging
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from apps.analytics.services import track
from apps.bots.models import Contact, Lead
from apps.common.i18n import L

from .engine import FlowEngine, Incoming, Outgoing
from .models import Attachment, BotEvent, Conversation, Message

logger = logging.getLogger("botdelus.runtime")
SESSION_GAP = timedelta(hours=24)
PROFILE_FIELDS = ("first_name", "last_name", "username", "language_code")


def log_event(bot, code: str, message: str, level: str = BotEvent.Level.INFO, **data):
    try:
        BotEvent.objects.create(bot=bot, level=level, code=code[:64], message=message[:500], data=data)
    except Exception:  # pragma: no cover
        logger.exception("Could not store bot event")


def emit(bot, event: str, payload: dict):
    """Forward a business event to the workspace integrations (CRM, Sheets, webhooks)."""
    try:
        from apps.integrations.services import emit_event

        emit_event(bot, event, payload)
    except Exception:  # pragma: no cover - integrations must never break conversations
        logger.exception("Integration emit failed for %s", event)


def contact_payload(contact) -> dict:
    return {"id": str(contact.pk), "name": contact.display_name, "first_name": contact.first_name,
            "last_name": contact.last_name, "username": contact.username, "phone": contact.phone,
            "email": contact.email, "channel": contact.channel, "external_id": contact.external_id,
            "tags": contact.tags or []}


def get_or_create_contact(bot, channel: str, external_id: str, profile: dict | None = None) -> tuple[Contact, bool]:
    profile = {k: (str(v) if v is not None else "")[:150] for k, v in (profile or {}).items() if k in PROFILE_FIELDS}
    contact = Contact.objects.filter(bot=bot, channel=channel, external_id=external_id).first()
    created = False
    if contact is None:
        try:
            with transaction.atomic():
                contact = Contact.objects.create(bot=bot, channel=channel, external_id=external_id, **profile)
                created = True
        except IntegrityError:
            contact = Contact.objects.get(bot=bot, channel=channel, external_id=external_id)
    changed = [k for k, v in profile.items() if v and getattr(contact, k) != v]
    for key in changed:
        setattr(contact, key, profile[key])
    contact.last_seen_at = timezone.now()
    contact.is_blocked = False
    contact.save(update_fields=changed + ["last_seen_at", "is_blocked", "updated_at"])
    if created and channel != "playground":
        emit(bot, "contact.created", {"contact": contact_payload(contact)})
        from .sequences import auto_subscribe

        auto_subscribe(bot, contact)
    return contact, created


def get_conversation(bot, contact, channel: str, *, is_test: bool = False, chat_id: str = "") -> tuple[Conversation, bool]:
    conversation = (Conversation.objects.filter(bot=bot, contact=contact, is_test=is_test, chat_id=chat_id)
                    .exclude(status=Conversation.Status.CLOSED).order_by("-last_message_at").first())
    stale = (conversation is not None and conversation.status == Conversation.Status.ENDED
             and timezone.now() - conversation.last_message_at > SESSION_GAP)
    if conversation is None or stale:
        if stale:
            Conversation.objects.filter(pk=conversation.pk).update(status=Conversation.Status.CLOSED)
        conversation = Conversation.objects.create(bot=bot, contact=contact, channel=channel, is_test=is_test,
                                                   chat_id=chat_id, flow_version=bot.published_version)
        return conversation, True
    return conversation, False


def save_attachment(bot, contact, channel: str, *, kind: str, external_id: str = "", file=None, file_name: str = "",
                    mime_type: str = "", size: int = 0, data: dict | None = None) -> Attachment:
    attachment = Attachment(bot=bot, contact=contact, channel=channel, kind=kind, external_id=external_id[:600],
                            file_name=file_name[:255], mime_type=mime_type[:120], size=size or 0, data=data or {})
    if file is not None:
        attachment.file.save(file_name or "upload", file, save=False)
    attachment.save()
    return attachment


def attachment_dict(attachment: Attachment | None, url: str = "") -> dict | None:
    if attachment is None:
        return None
    value = attachment.as_value()
    value["id"] = str(attachment.pk)
    if url:
        value["url"] = url
    return value


def log_message(conversation, *, direction: str, sender: str, text: str = "", kind: str = "text",
                payload: dict | None = None, node_id: str = "", ai: bool = False, operator=None) -> Message:
    return Message.objects.create(
        conversation=conversation, bot_id=conversation.bot_id, direction=direction, sender=sender, kind=kind,
        text=text or "", payload=payload or {}, node_id=node_id, ai_generated=ai, operator=operator,
    )


def out_payload(out: Outgoing) -> dict:
    return {k: v for k, v in out.to_dict().items() if k not in ("text", "node_id", "ai") and v not in ("", [], None,
                                                                                                    False, 1, "inline")}


def log_outgoing(conversation, outs: list[Outgoing], *, sender: str = Message.Sender.BOT, operator=None):
    for out in outs:
        kind = "invoice" if out.invoice else "media" if (out.image_url or out.file_url) else "text"
        log_message(conversation, direction=Message.Direction.OUT, sender=sender, text=out.text or
                    (out.invoice or {}).get("title", ""), kind=kind, payload=out_payload(out), node_id=out.node_id,
                    ai=out.ai, operator=operator)


def history_for(conversation, limit: int = 10) -> list[dict]:
    messages = list(conversation.messages.exclude(text="").order_by("-created_at", "-id")[: limit + 1])[::-1]
    if messages and messages[-1].direction == Message.Direction.IN:
        messages = messages[:-1]  # the current user message is sent separately
    return [{"role": "user" if m.direction == Message.Direction.IN else "assistant", "content": m.text[:2000]}
            for m in messages[-limit:]]


def incoming_log_text(incoming: Incoming) -> str:
    if incoming.text:
        return incoming.text
    if incoming.attachment:
        return f"[{incoming.attachment.get('type', 'file')}]"
    return ""


def process_incoming(bot, *, channel: str, contact, conversation, incoming: Incoming, graph: dict, language: str,
                     test: bool = False, user=None, new_contact: bool = False,
                     new_conversation: bool = False) -> tuple[list[Outgoing], FlowEngine | None]:
    now = timezone.now()
    payload = {}
    if incoming.button:
        payload["button"] = incoming.button
    if incoming.attachment:
        payload["attachment"] = incoming.attachment
    if incoming.payment:
        payload["payment"] = incoming.payment
    log_message(conversation, direction=Message.Direction.IN, sender=Message.Sender.USER,
                text=incoming_log_text(incoming), kind=incoming.kind, payload=payload)
    Contact.objects.filter(pk=contact.pk).update(messages_count=F("messages_count") + 1, last_seen_at=now)

    restart = incoming.kind == "start" or (incoming.text or "").strip().lower() in ("/start", "/restart")
    if conversation.needs_human and not restart and incoming.kind != "payment":
        Conversation.objects.filter(pk=conversation.pk).update(last_message_at=now,
                                                               message_count=F("message_count") + 1)
        if not test:
            track(bot, messages_in=1, new_contacts=int(new_contact))
        return [], None
    if restart:
        conversation.needs_human = False

    engine = FlowEngine(bot=bot, graph=graph, conversation=conversation, contact=contact, channel=channel,
                        language=language, history=lambda: history_for(conversation), test=test, user=user)
    outs = engine.handle(incoming)
    engine.apply_state()
    conversation.last_message_at = timezone.now()
    conversation.message_count = F("message_count") + 1 + len(outs)
    conversation.save()
    conversation.refresh_from_db(fields=["message_count"])
    contact.save(update_fields=["variables", "phone", "email", "tags", "updated_at"])
    log_outgoing(conversation, outs)

    if engine.handoff and not test:
        notify_handoff(bot, conversation, contact, notify=engine.vars.pop("_notify_handoff", True))
    if not test:
        from apps.bots.models import Bot

        Bot.objects.filter(pk=bot.pk).update(last_activity_at=now)
        track(bot, messages_in=1, messages_out=len(outs), ai_replies=engine.events["ai"],
              leads=engine.events["leads"], handoffs=engine.events["handoffs"],
              unanswered=engine.events["unanswered"], payments=engine.events["payments"],
              new_contacts=int(new_contact), conversations=int(new_conversation))
    return outs, engine


def create_lead(bot, contact, data: dict, *, title: str = "", channel: str = "", node_id: str = "",
                notify: bool = True) -> Lead:
    lead = Lead.objects.create(bot=bot, contact=contact, data=data, title=title[:200] or contact.display_name,
                               channel=channel, node_id=node_id)
    from apps.notifications.services import notify_workspace, send_lead_email

    summary = ", ".join(f"{k}: {v}" for k, v in list(data.items())[:4])
    users = notify_workspace(
        bot.workspace, kind="lead", title=L(f"New lead from {bot.name}", f"Новая заявка от бота {bot.name}"),
        body=L(summary, summary), data={"bot_id": str(bot.pk), "lead_id": str(lead.pk)},
        roles=("owner", "admin", "editor"),
    )
    if notify:
        for user in users[:5]:
            transaction.on_commit(lambda u=user: send_lead_email(u, bot, lead))
    emit(bot, "lead.created", {"contact": contact_payload(contact), "lead": {
        "id": str(lead.pk), "title": lead.title, "status": lead.status, "channel": channel, "data": data}})
    return lead


def notify_handoff(bot, conversation, contact, notify: bool = True):
    from apps.notifications.services import notify_workspace

    if notify:
        notify_workspace(
            bot.workspace, kind="handoff",
            title=L(f"{contact.display_name} asks for an operator", f"{contact.display_name} просит оператора"),
            body=L(f"Bot: {bot.name}", f"Бот: {bot.name}"),
            data={"bot_id": str(bot.pk), "conversation_id": str(conversation.pk)}, roles=("owner", "admin", "editor"),
        )
    emit(bot, "handoff.requested", {"contact": contact_payload(contact), "conversation_id": str(conversation.pk)})


def serialize_out(out: Outgoing) -> dict:
    data = out.to_dict()
    data["buttons"] = [{"id": b["token"], "label": b["label"]} for b in out.buttons]
    return data
