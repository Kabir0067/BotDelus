"""Proactive delivery: messages the bot (or an operator) sends first — on any channel."""
from __future__ import annotations

import logging
from datetime import timedelta

from django.utils import timezone

from apps.common.choices import META_CHANNELS

from .engine import Outgoing
from .models import Conversation, Message

logger = logging.getLogger("botdelus.runtime")
META_WINDOW = timedelta(hours=24)


class DeliveryError(Exception):
    def __init__(self, message: str, blocked: bool = False):
        super().__init__(message)
        self.blocked = blocked


def within_meta_window(contact) -> bool:
    return bool(contact.last_seen_at and timezone.now() - contact.last_seen_at <= META_WINDOW)


def deliver(bot, contact, outs: list[Outgoing], *, chat_id: str = "") -> None:
    """Send rendered messages through the contact's channel. Raises DeliveryError."""
    channel = contact.channel
    if channel == "telegram":
        from apps.bots.telegram import TelegramClient, TelegramError

        from .channels import send_telegram

        if not bot.telegram_connected:
            raise DeliveryError("telegram_not_connected")
        client = TelegramClient(bot.get_telegram_token())
        for out in outs:
            try:
                send_telegram(client, chat_id or contact.external_id, out)
            except TelegramError as exc:
                raise DeliveryError(exc.description, blocked=exc.blocked) from exc
    elif channel in META_CHANNELS:
        if not within_meta_window(contact):
            raise DeliveryError("outside_24h_window")
        from apps.channels.services import send_outs

        send_outs(bot, contact, outs)
    # web / playground: nothing to push — the widget fetches stored messages.


def latest_conversation(bot, contact) -> Conversation:
    conversation = (Conversation.objects.filter(bot=bot, contact=contact, is_test=False, chat_id="")
                    .exclude(status=Conversation.Status.CLOSED).order_by("-last_message_at").first())
    if conversation is None:
        conversation = Conversation.objects.create(bot=bot, contact=contact, channel=contact.channel,
                                                   flow_version=bot.published_version,
                                                   status=Conversation.Status.ENDED, state={"started": True})
    return conversation


def send_proactive(bot, contact, outs: list[Outgoing], *, sender: str = Message.Sender.BOT, operator=None,
                   conversation: Conversation | None = None) -> Conversation:
    """Deliver + store messages in the inbox. Raises DeliveryError (nothing is stored then)."""
    from .services import log_outgoing

    conversation = conversation or latest_conversation(bot, contact)
    deliver(bot, contact, outs, chat_id=conversation.chat_id)
    log_outgoing(conversation, outs, sender=sender, operator=operator)
    Conversation.objects.filter(pk=conversation.pk).update(last_message_at=timezone.now())
    return conversation
