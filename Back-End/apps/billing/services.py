"""Plans, limits and monthly usage metering."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from apps.common.exceptions import AppError
from apps.common.i18n import L

from .models import Plan, Subscription, UsageCounter

MONTHLY_METRICS = {"messages": "max_messages_month", "ai_requests": "max_ai_requests_month"}
COUNT_LIMITS = {"bots": "max_bots", "members": "max_members", "knowledge_sources": "max_knowledge_sources"}
RESOURCE_LABELS = {
    "bots": L("bots", "ботов"),
    "members": L("team members", "участников"),
    "knowledge_sources": L("knowledge sources", "источников знаний"),
    "messages": L("messages this month", "сообщений в этом месяце"),
    "ai_requests": L("AI requests this month", "AI-запросов в этом месяце"),
}


def current_period() -> str:
    return timezone.localdate().strftime("%Y-%m")


def get_plan_by_code(code: str) -> Plan:
    plan = Plan.objects.filter(code=code).first()
    if plan is None:
        from .plans import seed_plans

        seed_plans()
        plan = Plan.objects.filter(code=code).first() or Plan.objects.order_by("sort_order").first()
    return plan


def start_subscription(workspace) -> Subscription:
    now = timezone.now()
    if settings.TRIAL_DAYS > 0:
        return Subscription.objects.create(
            workspace=workspace, plan=get_plan_by_code(settings.TRIAL_PLAN), status=Subscription.Status.TRIALING,
            trial_ends_at=now + timedelta(days=settings.TRIAL_DAYS), current_period_start=now,
            current_period_end=now + timedelta(days=settings.TRIAL_DAYS),
        )
    return Subscription.objects.create(workspace=workspace, plan=get_plan_by_code(settings.DEFAULT_PLAN))


def get_subscription(workspace) -> Subscription:
    sub = Subscription.objects.select_related("plan").filter(workspace=workspace).first()
    if sub is None:
        try:
            with transaction.atomic():
                sub = start_subscription(workspace)
        except IntegrityError:
            sub = Subscription.objects.select_related("plan").get(workspace=workspace)
    if sub.status == Subscription.Status.TRIALING and sub.trial_ends_at and sub.trial_ends_at <= timezone.now():
        downgrade_to_free(sub)
    return sub


def downgrade_to_free(sub: Subscription):
    sub.plan = get_plan_by_code(settings.DEFAULT_PLAN)
    sub.status = Subscription.Status.ACTIVE
    sub.current_period_start = timezone.now()
    sub.current_period_end = None
    sub.save(update_fields=["plan", "status", "current_period_start", "current_period_end", "updated_at"])


def get_plan(workspace) -> Plan:
    return get_subscription(workspace).plan


def has_feature(workspace, feature: str) -> bool:
    return get_plan(workspace).has_feature(feature)


def require_feature(workspace, feature: str):
    if not has_feature(workspace, feature):
        from .plans import FEATURE_LABELS

        raise AppError("billing.feature_unavailable", 402, feature=FEATURE_LABELS.get(feature, {"en": feature}),
                       extra={"feature": feature, "upgrade_required": True})


def check_limit(workspace, resource: str, current_count: int):
    limit = getattr(get_plan(workspace), COUNT_LIMITS[resource])
    if current_count >= limit:
        raise AppError("billing.limit_reached", 402, resource=RESOURCE_LABELS[resource], limit=limit,
                       extra={"resource": resource, "limit": limit, "upgrade_required": True})


def usage_value(workspace, metric: str, period: str | None = None) -> int:
    return (
        UsageCounter.objects.filter(workspace=workspace, period=period or current_period(), metric=metric)
        .values_list("value", flat=True)
        .first()
        or 0
    )


def increment(workspace, metric: str, amount: int = 1):
    period = current_period()
    updated = UsageCounter.objects.filter(workspace=workspace, period=period, metric=metric).update(
        value=F("value") + amount
    )
    if not updated:
        try:
            with transaction.atomic():
                UsageCounter.objects.create(workspace=workspace, period=period, metric=metric, value=amount)
        except IntegrityError:
            UsageCounter.objects.filter(workspace=workspace, period=period, metric=metric).update(
                value=F("value") + amount
            )


def consume(workspace, metric: str, amount: int = 1) -> bool:
    """Increment a monthly metric if within the plan limit. Returns False when the quota is exhausted."""
    limit = getattr(get_plan(workspace), MONTHLY_METRICS[metric])
    if usage_value(workspace, metric) + amount > limit:
        return False
    increment(workspace, metric, amount)
    return True


def ensure_quota(workspace, metric: str, amount: int = 1):
    if not consume(workspace, metric, amount):
        limit = getattr(get_plan(workspace), MONTHLY_METRICS[metric])
        raise AppError("billing.limit_reached", 402, resource=RESOURCE_LABELS[metric], limit=limit,
                       extra={"resource": metric, "limit": limit, "upgrade_required": True})


def usage_summary(workspace) -> dict:
    from apps.bots.models import Bot
    from apps.workspaces.models import Membership

    plan = get_plan(workspace)
    return {
        "bots": {"used": Bot.objects.alive().filter(workspace=workspace).count(), "limit": plan.max_bots},
        "members": {"used": Membership.objects.filter(workspace=workspace).count(), "limit": plan.max_members},
        "messages": {"used": usage_value(workspace, "messages"), "limit": plan.max_messages_month},
        "ai_requests": {"used": usage_value(workspace, "ai_requests"), "limit": plan.max_ai_requests_month},
        "knowledge_sources_per_bot": {"used": None, "limit": plan.max_knowledge_sources},
        "period": current_period(),
    }


def set_plan(workspace, plan_code: str, *, days: int | None = None, note: str = "") -> Subscription:
    sub = get_subscription(workspace)
    sub.plan = get_plan_by_code(plan_code)
    sub.status = Subscription.Status.ACTIVE
    sub.trial_ends_at = None
    sub.current_period_start = timezone.now()
    sub.current_period_end = timezone.now() + timedelta(days=days) if days else None
    if note:
        sub.notes = f"{sub.notes}\n{timezone.now():%Y-%m-%d}: {note}".strip()
    sub.save()
    return sub
