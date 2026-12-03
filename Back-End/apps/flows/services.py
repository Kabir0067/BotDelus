from __future__ import annotations

import json

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.billing.services import has_feature
from apps.common.exceptions import AppError
from apps.workspaces.services import audit

from .graph import checksum, empty_graph
from .models import Flow, FlowVersion
from .validator import validate_graph

MAX_GRAPH_BYTES = 1_500_000


def get_flow(bot) -> Flow:
    flow = Flow.objects.filter(bot=bot).first()
    if flow is None:
        flow, _ = Flow.objects.get_or_create(bot=bot, defaults={"graph": empty_graph()})
    return flow


def save_draft(bot, graph: dict, user, *, revision: int | None = None) -> Flow:
    if not isinstance(graph, dict) or not isinstance(graph.get("nodes"), list):
        raise AppError("flow.invalid_structure", field="graph")
    if len(json.dumps(graph, ensure_ascii=False)) > MAX_GRAPH_BYTES:
        raise AppError("flows.too_large", field="graph")
    with transaction.atomic():
        flow = Flow.objects.select_for_update().get(pk=get_flow(bot).pk)
        if revision is not None and revision != flow.revision:
            raise AppError("flows.conflict", 409, extra={"revision": flow.revision})
        flow.graph = graph
        flow.revision += 1
        flow.updated_by = user
        flow.save(update_fields=["graph", "revision", "updated_by", "updated_at"])
    return flow


def publish(bot, user, *, note: str = "", language: str = "en", request=None) -> tuple[FlowVersion, dict]:
    flow = get_flow(bot)
    report = validate_graph(flow.graph, language)
    if not report["valid"]:
        raise AppError("flows.invalid", extra={"validation": report})
    from .nodes import NODE_TYPES

    for node_kind in report["stats"]["by_type"]:
        feature = NODE_TYPES.get(node_kind, {}).get("feature")
        if feature and not has_feature(bot.workspace, feature):
            from apps.billing.services import require_feature

            require_feature(bot.workspace, feature)
    with transaction.atomic():
        number = (FlowVersion.objects.filter(bot=bot).aggregate(m=Max("number"))["m"] or 0) + 1
        version = FlowVersion.objects.create(bot=bot, number=number, graph=flow.graph, checksum=checksum(flow.graph),
                                             note=note[:200], published_by=user)
        bot.published_version = version
        bot.published_at = timezone.now()
        if bot.status in (bot.Status.DRAFT, bot.Status.ERROR):
            bot.status = bot.Status.ACTIVE
        bot.save(update_fields=["published_version", "published_at", "status", "updated_at"])
    webhook = {"telegram_connected": bot.telegram_connected, "ok": None, "error": ""}
    if bot.telegram_connected and bot.status == bot.Status.ACTIVE:
        from apps.bots.services import ensure_webhook

        webhook["ok"], webhook["error"] = ensure_webhook(bot)
    audit(bot.workspace, user, "bot.published", bot, request, version=number)
    return version, {"validation": report, "webhook": webhook}


def restore_version(bot, number: int, user) -> Flow:
    version = FlowVersion.objects.filter(bot=bot, number=number).first()
    if version is None:
        raise AppError("common.not_found", 404)
    return save_draft(bot, version.graph, user)


def apply_template(bot, slug: str, language: str, user) -> Flow:
    from .templates import get_template, template_graph

    if get_template(slug) is None:
        raise AppError("flows.template_not_found", 404)
    return save_draft(bot, template_graph(slug, language), user)
