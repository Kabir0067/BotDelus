"""Audience segmentation for broadcasts."""
from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.bots.models import Contact
from apps.common.choices import META_CHANNELS
from apps.common.i18n import language_from_locale


def _lower(items) -> set[str]:
    return {str(x).strip().lower() for x in items or [] if str(x).strip()}


def matches(contact, segment: dict) -> bool:
    tags = _lower(contact.tags)
    if segment.get("tags_any") and not tags & _lower(segment["tags_any"]):
        return False
    if segment.get("tags_all") and not _lower(segment["tags_all"]) <= tags:
        return False
    if segment.get("exclude_tags") and tags & _lower(segment["exclude_tags"]):
        return False
    if segment.get("language") in ("en", "ru", "tg") and language_from_locale(contact.language_code) != segment["language"]:
        return False
    for name, expected in (segment.get("variables") or {}).items():
        if str((contact.variables or {}).get(name, "")).strip().lower() != str(expected).strip().lower():
            return False
    return True


def audience(bot, channels: list[str], segment: dict | None = None):
    """Iterator of contacts that should receive a broadcast."""
    segment = segment or {}
    now = timezone.now()
    qs = Contact.objects.filter(bot=bot, channel__in=channels or ["telegram"], is_blocked=False)
    days = segment.get("active_within_days")
    if days:
        qs = qs.filter(last_seen_at__gte=now - timedelta(days=int(days)))
    if segment.get("has_lead") is True:
        qs = qs.filter(leads__isnull=False).distinct()
    elif segment.get("has_lead") is False:
        qs = qs.filter(leads__isnull=True)
    if segment.get("has_paid") is True:
        qs = qs.filter(orders__status="paid").distinct()
    for contact in qs.iterator(chunk_size=500):
        if contact.channel in META_CHANNELS and (not contact.last_seen_at or now - contact.last_seen_at > timedelta(hours=24)):
            continue  # Meta: free-form messages only within 24 h of the user's last message
        if matches(contact, segment):
            yield contact
