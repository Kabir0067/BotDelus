"""Channel adapters: Telegram, website widget and the builder playground."""
from __future__ import annotations

import io
import logging
import uuid

from django.conf import settings
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.utils import timezone

from apps.billing.services import consume
from apps.bots.models import Bot, Contact
from apps.bots.telegram import TelegramClient, TelegramError
from apps.common.i18n import L, normalize_language
from apps.common.messages import t
from apps.common.text import markdown_to_telegram_html

from .engine import Incoming, Outgoing
from .models import Attachment, BotEvent, Conversation, Message, Order
from .services import (
    attachment_dict, contact_payload, emit, get_conversation, get_or_create_contact, log_event, process_incoming,
    save_attachment, serialize_out,
)

logger = logging.getLogger("botdelus.runtime")
TG_LIMIT = 4096


# --------------------------------------------------------------------------- quota helper
def allow_message(bot) -> bool:
    if consume(bot.workspace, "messages"):
        return True
    key = f"quota-warned:{bot.workspace_id}:{timezone.localdate()}"
    if cache.add(key, 1, 86400):
        from apps.notifications.services import notify_workspace

        notify_workspace(bot.workspace, kind="billing",
                         title=L("Monthly message limit reached", "Достигнут месячный лимит сообщений"),
                         body=L("Your bots stopped answering. Upgrade the plan to continue.",
                                "Боты перестали отвечать. Повысьте тариф, чтобы продолжить."))
    log_event(bot, "quota_exceeded", "Monthly message limit reached", BotEvent.Level.WARNING)
    return False


# --------------------------------------------------------------------------- Telegram: sending
def _rows(items: list[dict], columns: int) -> list[list[dict]]:
    columns = max(1, min(columns or 1, 4))
    return [items[i:i + columns] for i in range(0, len(items), columns)]


def _markup(out: Outgoing, language: str = "en") -> dict | None:
    if out.request == "contact":
        return {"keyboard": [[{"text": t("runtime.share_phone", language), "request_contact": True}]],
                "resize_keyboard": True, "one_time_keyboard": True}
    if out.request == "location":
        return {"keyboard": [[{"text": t("runtime.share_location", language), "request_location": True}]],
                "resize_keyboard": True, "one_time_keyboard": True}
    if out.keyboard == "reply" and out.buttons:
        return {"keyboard": _rows([{"text": b["label"][:64]} for b in out.buttons], out.columns),
                "resize_keyboard": True, "one_time_keyboard": True}
    rows = _rows([{"text": b["label"][:64], "callback_data": b["token"]} for b in out.buttons], out.columns)
    rows += [[{"text": link["label"][:64], "url": link["url"]}] for link in out.links if link.get("url")]
    if rows:
        return {"inline_keyboard": rows}
    if out.remove_keyboard:
        return {"remove_keyboard": True}
    return None


def _split(text: str, limit: int = TG_LIMIT) -> list[str]:
    parts = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        cut = cut if cut > limit // 2 else limit
        parts.append(text[:cut])
        text = text[cut:].lstrip()
    return parts + [text] if text else parts


def _send_text(client: TelegramClient, chat_id, text: str, markup: dict | None):
    chunks = _split(text) or [""]
    for index, chunk in enumerate(chunks):
        payload = {"chat_id": chat_id, "text": markdown_to_telegram_html(chunk), "parse_mode": "HTML"}
        if markup and index == len(chunks) - 1:
            payload["reply_markup"] = markup
        try:
            client.call("sendMessage", payload)
        except TelegramError as exc:
            if "parse" not in exc.description.lower():
                raise
            payload.pop("parse_mode")
            payload["text"] = chunk
            client.call("sendMessage", payload)


def send_telegram(client: TelegramClient, chat_id, out: Outgoing, language: str = "en"):
    if out.invoice:
        invoice = out.invoice
        payload = {"chat_id": chat_id, "title": invoice["title"], "description": invoice["description"],
                   "payload": invoice["payload"], "currency": invoice["currency"], "prices": invoice["prices"],
                   "provider_token": invoice.get("provider_token", "")}
        if invoice.get("photo_url"):
            payload["photo_url"] = invoice["photo_url"]
        client.call("sendInvoice", payload)
        return
    markup = _markup(out, language)
    media_method, media_key, media_url = None, None, ""
    if out.image_url:
        media_method, media_key, media_url = "sendPhoto", "photo", out.image_url
    elif out.file_url:
        media_method, media_key, media_url = "sendDocument", "document", out.file_url
    if media_method:
        caption_fits = len(out.text) <= 1000
        payload = {"chat_id": chat_id, media_key: media_url}
        if caption_fits and out.text:
            payload.update(caption=markdown_to_telegram_html(out.text), parse_mode="HTML")
        if caption_fits and markup:
            payload["reply_markup"] = markup
        client.call(media_method, payload)
        if not caption_fits:
            _send_text(client, chat_id, out.text, markup)
        return
    if out.text or markup:
        _send_text(client, chat_id, out.text or "👇", markup)


def deliver_telegram(bot, client: TelegramClient, chat_id, outs: list[Outgoing], contact=None, language: str = "en"):
    for out in outs:
        try:
            send_telegram(client, chat_id, out, language)
        except TelegramError as exc:
            if exc.blocked and contact is not None:
                Contact.objects.filter(pk=contact.pk).update(is_blocked=True)
                return
            log_event(bot, "telegram_send_failed", exc.description, BotEvent.Level.ERROR, node_id=out.node_id)
            return


# --------------------------------------------------------------------------- Telegram: receiving
def _telegram_attachment(bot, contact, client: TelegramClient, message: dict, language: str):
    """Store the media of a Telegram message → (attachment dict, extra text)."""
    kind, file_id, name, mime, size, data = None, "", "", "", 0, {}
    if message.get("photo"):
        photo = message["photo"][-1]
        kind, file_id, size = "photo", photo.get("file_id", ""), photo.get("file_size", 0)
    for key in ("document", "voice", "audio", "video", "video_note", "sticker"):
        if not kind and message.get(key):
            item = message[key]
            kind = {"video_note": "video"}.get(key, key)
            file_id, name = item.get("file_id", ""), item.get("file_name", "")
            mime, size = item.get("mime_type", ""), item.get("file_size", 0)
    if not kind and message.get("location"):
        loc = message["location"]
        kind, data = "location", {"latitude": loc.get("latitude"), "longitude": loc.get("longitude")}
    if not kind and message.get("contact"):
        kind, data = "contact", {"phone_number": message["contact"].get("phone_number", ""),
                                 "first_name": message["contact"].get("first_name", "")}
    if not kind:
        return None, ""
    extra_text = ""
    if kind in ("voice", "audio") and bot.voice_transcription and settings.GROQ_API_KEYS and file_id:
        try:
            from .voice import transcribe

            audio, path = client.download_file(file_id, settings.VOICE_MAX_MB * 1024 * 1024)
            extra_text = transcribe(audio, path.rsplit("/", 1)[-1] or "voice.ogg", language)
            if extra_text:
                data["transcript"] = extra_text
        except TelegramError as exc:
            logger.info("Voice download failed: %s", exc)
    attachment = save_attachment(bot, contact, "telegram", kind=kind, external_id=file_id, file_name=name,
                                 mime_type=mime, size=size, data=data)
    return attachment_dict(attachment), extra_text


def _handle_pre_checkout(bot, client: TelegramClient, query: dict):
    order = Order.objects.filter(bot=bot, payload=query.get("invoice_payload", "")).first()
    ok = (order is not None and order.status == Order.Status.PENDING and order.currency == query.get("currency")
          and order.minor_amount == int(query.get("total_amount") or 0))
    payload = {"pre_checkout_query_id": query.get("id"), "ok": ok}
    if not ok:
        payload["error_message"] = "Order is no longer available"
    client.call("answerPreCheckoutQuery", payload)


def _mark_paid(bot, payment: dict) -> Order | None:
    order = Order.objects.select_related("contact").filter(bot=bot, payload=payment.get("invoice_payload", "")).first()
    if order is None or order.status == Order.Status.PAID:
        return order
    order.status = Order.Status.PAID
    order.paid_at = timezone.now()
    order.telegram_charge_id = payment.get("telegram_payment_charge_id", "")[:255]
    order.provider_charge_id = payment.get("provider_payment_charge_id", "")[:255]
    order.data = {**(order.data or {}), "order_info": payment.get("order_info") or {}}
    order.save()
    from apps.notifications.services import notify_workspace

    amount = f"{order.amount.normalize():f} {order.currency}"
    notify_workspace(bot.workspace, kind="billing", title=L(f"Payment received: {amount}", f"Оплата получена: {amount}"),
                     body=L(f"{order.title} · {bot.name}", f"{order.title} · {bot.name}"),
                     data={"bot_id": str(bot.pk), "order_id": str(order.pk)}, roles=("owner", "admin", "editor"))
    emit(bot, "payment.paid", {"contact": contact_payload(order.contact) if order.contact else {}, "order": {
        "id": str(order.pk), "title": order.title, "amount": str(order.amount), "currency": order.currency,
        "status": order.status}})
    return order


def _addressed_to_bot(bot, message: dict, text: str) -> tuple[bool, str]:
    """Group rules: commands, @mentions and replies to the bot are processed in 'mentions' mode."""
    username = (bot.telegram_username or "").lower()
    mention = f"@{username}" if username else ""
    if bot.group_mode == Bot.GroupMode.ALL:
        return True, text.replace(f"@{bot.telegram_username}", "").strip() if mention else text
    reply_to = (message.get("reply_to_message") or {}).get("from") or {}
    if text.startswith("/"):
        command = text.split()[0].lower()
        if "@" not in command or command.endswith(mention):
            return True, text
        return False, text
    if mention and mention in text.lower():
        return True, " ".join(w for w in text.split() if w.lower() != mention).strip()
    if reply_to.get("id") and reply_to.get("id") == bot.telegram_bot_id:
        return True, text
    return False, text


def process_telegram_update(bot_id: str, update: dict):
    bot = Bot.objects.alive().select_related("workspace", "published_version", "ai_credential").filter(pk=bot_id).first()
    if bot is None or not bot.is_live or not bot.telegram_connected:
        return
    client = TelegramClient(bot.get_telegram_token())
    if "pre_checkout_query" in update:
        _handle_pre_checkout(bot, client, update["pre_checkout_query"])
        return
    if "my_chat_member" in update:
        member = update["my_chat_member"]
        status = (member.get("new_chat_member") or {}).get("status")
        chat = member.get("chat") or {}
        user_id = str((member.get("from") or {}).get("id", ""))
        if chat.get("type") == "private" and user_id and status in ("kicked", "member"):
            Contact.objects.filter(bot=bot, channel="telegram", external_id=user_id).update(is_blocked=status == "kicked")
        return

    callback = update.get("callback_query")
    message = update.get("message") or update.get("edited_message")
    if callback:
        sender = callback.get("from") or {}
        chat = (callback.get("message") or {}).get("chat") or {"id": sender.get("id"), "type": "private"}
        client.answer_callback(callback.get("id", ""))
    elif message:
        sender = message.get("from") or {}
        chat = message.get("chat") or {}
    else:
        return
    if not sender.get("id") or sender.get("is_bot"):
        return
    chat_type = chat.get("type") or "private"
    is_group = chat_type in ("group", "supergroup")
    if chat_type not in ("private", "group", "supergroup") or (is_group and bot.group_mode == Bot.GroupMode.OFF):
        return

    text = ""
    if message:
        text = message.get("text") or message.get("caption") or ""
        if is_group and not message.get("successful_payment"):
            addressed, text = _addressed_to_bot(bot, message, text)
            if not addressed:
                return
    if not allow_message(bot):
        return

    contact, new_contact = get_or_create_contact(bot, "telegram", str(sender["id"]), sender)
    conversation, new_conversation = get_conversation(bot, contact, "telegram",
                                                      chat_id=str(chat["id"]) if is_group else "")
    language = bot.resolved_language(sender.get("language_code"))
    if callback:
        incoming = Incoming(kind="button", button=str(callback.get("data") or ""))
    elif message.get("successful_payment"):
        order = _mark_paid(bot, message["successful_payment"])
        incoming = Incoming(kind="payment", payment={"order_id": str(order.pk) if order else ""})
    else:
        attachment, transcript = _telegram_attachment(bot, contact, client, message, language)
        if attachment and attachment.get("type") == "contact" and not text:
            text = attachment.get("phone_number", "")
        text = text or transcript
        kind = "command" if text.startswith("/") else ("text" if text else "media")
        incoming = Incoming(kind=kind, text=text, attachment=attachment)
    if incoming.kind in ("text", "command") and bot.ai_enabled:
        client.send_chat_action(chat["id"])
    outs, _ = process_incoming(bot, channel="telegram", contact=contact, conversation=conversation,
                               incoming=incoming, graph=bot.published_version.graph, language=language,
                               new_contact=new_contact, new_conversation=new_conversation)
    deliver_telegram(bot, client, chat["id"], outs, None if is_group else contact, language)


# --------------------------------------------------------------------------- web widget
def web_bot(bot_id) -> Bot | None:
    return (Bot.objects.alive().select_related("workspace", "published_version", "ai_credential")
            .filter(pk=bot_id, web_enabled=True, status=Bot.Status.ACTIVE, published_version__isnull=False).first())


_web_bot = web_bot  # backwards compatible alias


def web_message(bot: Bot, *, session_id: str | None, text: str = "", button: str = "", start: bool = False,
                language: str = "en", profile: dict | None = None, upload=None) -> dict:
    session_id = (session_id or uuid.uuid4().hex)[:64]
    contact, new_contact = get_or_create_contact(bot, "web", session_id, profile or {})
    conversation, new_conversation = get_conversation(bot, contact, "web")
    if start:
        if not new_conversation and conversation.messages.exists():
            return {"session_id": session_id, "messages": [], "resumed": True}
        incoming = Incoming(kind="start")
    elif upload is not None:
        content_type = getattr(upload, "content_type", "") or ""
        kind = ("photo" if content_type.startswith("image/") else "voice" if content_type.startswith("audio/")
                else "video" if content_type.startswith("video/") else "document")
        attachment = save_attachment(bot, contact, "web", kind=kind, file=upload, file_name=upload.name,
                                     mime_type=content_type, size=upload.size)
        incoming = Incoming(kind="media", text=text, attachment=attachment_dict(attachment))
    else:
        incoming = Incoming(kind="button" if button else ("command" if text.startswith("/") else "text"),
                            text=text, button=button)
    if not allow_message(bot):
        return {"session_id": session_id, "messages": [], "resumed": False}
    outs, _ = process_incoming(bot, channel="web", contact=contact, conversation=conversation, incoming=incoming,
                               graph=bot.published_version.graph, language=bot.resolved_language(language),
                               new_contact=new_contact, new_conversation=new_conversation)
    return {"session_id": session_id, "messages": [serialize_out(o) for o in outs], "resumed": False}


def web_history(bot: Bot, session_id: str, after: int | None = None) -> list[dict]:
    contact = Contact.objects.filter(bot=bot, channel="web", external_id=session_id).first()
    if contact is None:
        return []
    qs = Message.objects.filter(conversation__contact=contact, conversation__bot=bot)
    if after:
        qs = qs.filter(id__gt=after)
    rows = list(qs.order_by("-id")[:100])[::-1]
    return [{"id": m.id, "direction": m.direction, "sender": m.sender, "text": m.text,
             "buttons": [{"id": b.get("token"), "label": b.get("label")} for b in m.payload.get("buttons", [])],
             "links": m.payload.get("links", []), "image_url": m.payload.get("image_url", ""),
             "file_url": m.payload.get("file_url", ""), "created_at": m.created_at.isoformat()} for m in rows]


# --------------------------------------------------------------------------- playground
SIMULATED = {
    "photo": {"type": "photo", "file_name": "photo.jpg"},
    "document": {"type": "document", "file_name": "document.pdf"},
    "voice": {"type": "voice", "file_name": "voice.ogg"},
    "location": {"type": "location", "latitude": 38.5598, "longitude": 68.7870},
    "contact": {"type": "contact", "phone_number": "+992900000000"},
}


def playground_message(bot: Bot, user, *, text: str = "", button: str = "", reset: bool = False,
                       source: str = "draft", language: str | None = None, attachment_type: str = "") -> dict:
    from apps.flows.services import get_flow

    graph = bot.published_version.graph if source == "published" and bot.published_version_id else get_flow(bot).graph
    contact, _ = get_or_create_contact(bot, "playground", f"pg:{user.pk}",
                                       {"first_name": user.first_name or user.display_name,
                                        "last_name": user.last_name, "username": user.email.split("@")[0]})
    if reset:
        Conversation.objects.filter(bot=bot, contact=contact, is_test=True).update(status=Conversation.Status.CLOSED)
        contact.variables, contact.tags = {}, []
        contact.save(update_fields=["variables", "tags", "updated_at"])
    conversation, created = get_conversation(bot, contact, "playground", is_test=True)
    if attachment_type in SIMULATED:
        attachment = dict(SIMULATED[attachment_type])
        if attachment_type == "voice" and text:
            attachment["transcript"] = text
        if attachment_type == "contact" and text:
            attachment["phone_number"] = text
        incoming = Incoming(kind="media", text=text if attachment_type == "voice" else "", attachment=attachment)
    elif created or reset or (not text and not button):
        incoming = Incoming(kind="start")
    else:
        incoming = Incoming(kind="button" if button else ("command" if text.startswith("/") else "text"),
                            text=text, button=button)
    lang = normalize_language(language) if language else bot.resolved_language(user.language)
    outs, engine = process_incoming(bot, channel="playground", contact=contact, conversation=conversation,
                                    incoming=incoming, graph=graph, language=lang, test=True, user=user)
    conversation.refresh_from_db()
    contact.refresh_from_db(fields=["tags"])
    return {
        "conversation_id": str(conversation.pk),
        "messages": [serialize_out(o) for o in outs],
        "state": {"current_node": conversation.current_node_id, "waiting": conversation.waiting,
                  "status": conversation.status, "variables": {k: v for k, v in (conversation.state or {})
                                                                .get("vars", {}).items() if not k.startswith("_")},
                  "tags": contact.tags or []},
        "trace": engine.trace if engine else [],
    }


__all__ = ["Attachment", "ContentFile", "io"]
