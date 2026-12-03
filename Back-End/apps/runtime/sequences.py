"""Drip sequences (auto-funnels): timed message chains per contact."""
from __future__ import annotations

import logging
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.common.text import render_template

from .engine import Outgoing
from .models import Sequence, SequenceStep, SequenceSubscription

logger = logging.getLogger("botdelus.runtime")


def _first_run_at(sequence: Sequence):
    first = SequenceStep.objects.filter(sequence=sequence).order_by("position").first()
    return timezone.now() + timedelta(minutes=first.delay_minutes) if first else None


def subscribe(bot, sequence_or_id, contact) -> SequenceSubscription | None:
    sequence = sequence_or_id if isinstance(sequence_or_id, Sequence) else (
        Sequence.objects.filter(bot=bot, pk=sequence_or_id, is_active=True).first())
    if sequence is None or contact.channel == "playground":
        return None
    run_at = _first_run_at(sequence)
    if run_at is None:
        return None
    try:
        with transaction.atomic():
            sub, created = SequenceSubscription.objects.get_or_create(
                sequence=sequence, contact=contact, defaults={"next_run_at": run_at})
    except IntegrityError:
        sub, created = SequenceSubscription.objects.get(sequence=sequence, contact=contact), False
    if not created and sub.status != SequenceSubscription.Status.ACTIVE:
        sub.status, sub.next_step, sub.next_run_at = SequenceSubscription.Status.ACTIVE, 0, run_at
        sub.save(update_fields=["status", "next_step", "next_run_at", "updated_at"])
    return sub


def unsubscribe(bot, sequence_id, contact):
    SequenceSubscription.objects.filter(sequence__bot=bot, sequence_id=sequence_id, contact=contact,
                                        status=SequenceSubscription.Status.ACTIVE).update(
        status=SequenceSubscription.Status.STOPPED, next_run_at=None)


def auto_subscribe(bot, contact):
    for sequence in Sequence.objects.filter(bot=bot, is_active=True, trigger=Sequence.Trigger.FIRST_MESSAGE):
        subscribe(bot, sequence, contact)


def process_due(limit: int = 500) -> int:
    from .delivery import DeliveryError, send_proactive

    now = timezone.now()
    due = (SequenceSubscription.objects.select_related("sequence__bot__workspace", "contact")
           .filter(status=SequenceSubscription.Status.ACTIVE, next_run_at__lte=now)
           .order_by("next_run_at")[:limit])
    sent = 0
    for sub in due:
        sequence, contact = sub.sequence, sub.contact
        steps = list(sequence.steps.order_by("position"))
        if not sequence.is_active or sequence.bot.deleted_at or contact.is_blocked or sub.next_step >= len(steps):
            sub.status = (SequenceSubscription.Status.COMPLETED if sub.next_step >= len(steps)
                          else SequenceSubscription.Status.STOPPED)
            sub.next_run_at = None
            sub.save(update_fields=["status", "next_run_at", "updated_at"])
            continue
        step = steps[sub.next_step]
        context = {"first_name": contact.first_name, "last_name": contact.last_name, "username": contact.username,
                   "phone": contact.phone, "email": contact.email, "bot_name": sequence.bot.name,
                   **(contact.variables or {})}
        out = Outgoing(text=render_template(step.text, context), image_url=step.image_url,
                       links=[b for b in step.link_buttons or [] if isinstance(b, dict) and b.get("url")])
        try:
            send_proactive(sequence.bot, contact, [out])
            sent += 1
        except DeliveryError as exc:
            logger.info("Sequence step skipped for contact %s: %s", contact.pk, exc)
            if exc.blocked:
                type(contact).objects.filter(pk=contact.pk).update(is_blocked=True)
        sub.next_step += 1
        sub.last_sent_at = now
        if sub.next_step < len(steps):
            sub.next_run_at = now + timedelta(minutes=steps[sub.next_step].delay_minutes)
        else:
            sub.status, sub.next_run_at = SequenceSubscription.Status.COMPLETED, None
        sub.save(update_fields=["next_step", "next_run_at", "last_sent_at", "status", "updated_at"])
    return sent
