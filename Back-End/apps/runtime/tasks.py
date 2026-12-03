import logging
import time
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger("botdelus.runtime")


@shared_task(bind=True, max_retries=3, default_retry_delay=5, acks_late=True)
def process_telegram_update(self, bot_id: str, update: dict):
    from .channels import process_telegram_update as handle

    try:
        handle(bot_id, update)
    except Exception as exc:  # pragma: no cover - logged and retried
        logger.exception("Telegram update failed for bot %s", bot_id)
        from apps.bots.models import Bot

        from .services import log_event

        bot = Bot.objects.filter(pk=bot_id).first()
        if bot is not None:
            log_event(bot, "update_failed", str(exc)[:500], "error")
        if self.request.called_directly or self.request.is_eager:
            raise
        raise self.retry(exc=exc)


@shared_task
def resume_flow(conversation_id: str, node_id: str):
    from .delivery import DeliveryError, deliver
    from .engine import FlowEngine
    from .models import Conversation
    from .services import history_for, log_outgoing

    conversation = Conversation.objects.select_related("bot", "contact", "flow_version", "bot__workspace").filter(
        pk=conversation_id).first()
    if conversation is None or conversation.status == Conversation.Status.CLOSED:
        return
    bot = conversation.bot
    version = conversation.flow_version or bot.published_version
    engine = FlowEngine(bot=bot, graph=version.graph if version else {}, conversation=conversation,
                        contact=conversation.contact, channel=conversation.channel,
                        language=bot.resolved_language(conversation.contact.language_code),
                        history=lambda: history_for(conversation))
    engine.run_from(node_id)
    outs = engine.finalize()
    engine.apply_state()
    conversation.save()
    conversation.contact.save(update_fields=["variables", "tags", "updated_at"])
    log_outgoing(conversation, outs)
    try:
        deliver(bot, conversation.contact, outs, chat_id=conversation.chat_id)
    except DeliveryError as exc:
        logger.info("Delayed step not delivered: %s", exc)


@shared_task
def send_broadcast(broadcast_id: str):
    from apps.common.text import render_template

    from .delivery import DeliveryError, send_proactive
    from .engine import Outgoing
    from .models import Broadcast
    from .segments import audience

    broadcast = Broadcast.objects.select_related("bot__workspace").filter(pk=broadcast_id).first()
    if broadcast is None or broadcast.status != Broadcast.Status.QUEUED:
        return
    bot = broadcast.bot
    contacts = list(audience(bot, broadcast.channels or ["telegram"], broadcast.segment))
    Broadcast.objects.filter(pk=broadcast.pk).update(status=Broadcast.Status.SENDING, total=len(contacts),
                                                     started_at=timezone.now())
    links = [b for b in broadcast.link_buttons or [] if isinstance(b, dict) and b.get("url")]
    sent = failed = 0
    for index, contact in enumerate(contacts):
        if index and index % 50 == 0 and Broadcast.objects.filter(pk=broadcast.pk,
                                                                  status=Broadcast.Status.CANCELED).exists():
            return
        context = {"first_name": contact.first_name, "last_name": contact.last_name, "username": contact.username,
                   "bot_name": bot.name, **(contact.variables or {})}
        out = Outgoing(text=render_template(broadcast.text, context), image_url=broadcast.image_url, links=links)
        try:
            send_proactive(bot, contact, [out])
            sent += 1
        except DeliveryError as exc:
            failed += 1
            if exc.blocked:
                type(contact).objects.filter(pk=contact.pk).update(is_blocked=True)
        if index % 20 == 0:
            Broadcast.objects.filter(pk=broadcast.pk).update(sent=sent, failed=failed)
        time.sleep(0.04)  # stay under Telegram's ~30 msg/s limit
    Broadcast.objects.filter(pk=broadcast.pk).update(status=Broadcast.Status.DONE, sent=sent, failed=failed,
                                                     finished_at=timezone.now())


@shared_task
def run_scheduler():
    """Every minute: start scheduled broadcasts and send due sequence steps."""
    from .models import Broadcast
    from .sequences import process_due

    now = timezone.now()
    due = list(Broadcast.objects.filter(status=Broadcast.Status.SCHEDULED, scheduled_at__lte=now)
               .values_list("pk", flat=True))
    for pk in due:
        if Broadcast.objects.filter(pk=pk, status=Broadcast.Status.SCHEDULED).update(status=Broadcast.Status.QUEUED):
            send_broadcast.delay(str(pk))
    return {"broadcasts": len(due), "sequence_messages": process_due()}


@shared_task
def cleanup_runtime_data():
    from .models import BotEvent, Conversation, ProcessedEvent, ProcessedUpdate

    now = timezone.now()
    ProcessedUpdate.objects.filter(created_at__lt=now - timedelta(days=3)).delete()
    ProcessedEvent.objects.filter(created_at__lt=now - timedelta(days=3)).delete()
    BotEvent.objects.filter(created_at__lt=now - timedelta(days=60)).delete()
    Conversation.objects.filter(is_test=True, last_message_at__lt=now - timedelta(days=14)).delete()
