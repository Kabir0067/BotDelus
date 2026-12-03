"""Analytics: counters, dashboards, bot reports and AI insights."""
from __future__ import annotations

import json
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, F, Sum
from django.db.models.functions import ExtractHour, Lower
from django.utils import timezone

from .models import METRICS, DailyStat


def track(bot, day=None, **counts):
    counts = {k: int(v) for k, v in counts.items() if k in METRICS and v}
    if not counts:
        return
    day = day or timezone.localdate()
    updates = {k: F(k) + v for k, v in counts.items()}
    if DailyStat.objects.filter(bot=bot, date=day).update(**updates):
        return
    try:
        with transaction.atomic():
            DailyStat.objects.create(bot=bot, workspace_id=bot.workspace_id, date=day, **counts)
    except IntegrityError:
        DailyStat.objects.filter(bot=bot, date=day).update(**updates)


def _period(days: int):
    days = max(1, min(int(days or 30), 365))
    end = timezone.localdate()
    start = end - timedelta(days=days - 1)
    return days, start, end, start - timedelta(days=days), start - timedelta(days=1)


def _totals(qs) -> dict:
    agg = qs.aggregate(**{m: Sum(m) for m in METRICS})
    return {m: int(agg[m] or 0) for m in METRICS}


def _delta(current: dict, previous: dict) -> dict:
    out = {}
    for key, value in current.items():
        before = previous.get(key, 0)
        out[key] = None if before == 0 else round((value - before) / before * 100, 1)
    return out


def _series(qs, start, end) -> list[dict]:
    rows = {r["date"]: r for r in qs.values("date").annotate(**{m: Sum(m) for m in METRICS})}
    series, day = [], start
    while day <= end:
        row = rows.get(day, {})
        series.append({"date": day.isoformat(), **{m: int(row.get(m) or 0) for m in METRICS}})
        day += timedelta(days=1)
    return series


def overview(workspace, days: int = 30) -> dict:
    from apps.bots.models import Bot, Contact, Lead
    from apps.runtime.models import Conversation

    days, start, end, prev_start, prev_end = _period(days)
    base = DailyStat.objects.filter(workspace=workspace)
    current = base.filter(date__gte=start, date__lte=end)
    totals = _totals(current)
    previous = _totals(base.filter(date__gte=prev_start, date__lte=prev_end))
    bots = Bot.objects.alive().filter(workspace=workspace)
    top = (current.values("bot_id", "bot__name").annotate(messages=Sum("messages_in"), leads_total=Sum("leads"))
           .order_by("-messages")[:5])
    return {
        "period": {"days": days, "start": start.isoformat(), "end": end.isoformat()},
        "totals": totals,
        "change_percent": _delta(totals, previous),
        "series": _series(current, start, end),
        "bots": {"total": bots.count(), "active": bots.filter(status=Bot.Status.ACTIVE).count()},
        "contacts_total": Contact.objects.filter(bot__workspace=workspace).exclude(channel="playground").count(),
        "leads_new": Lead.objects.filter(bot__workspace=workspace, status=Lead.Status.NEW).count(),
        "open_handoffs": Conversation.objects.filter(bot__workspace=workspace, needs_human=True, is_test=False).count(),
        "top_bots": [{"bot_id": str(r["bot_id"]), "name": r["bot__name"], "messages": int(r["messages"] or 0),
                      "leads": int(r["leads_total"] or 0)} for r in top],
    }


def bot_report(bot, days: int = 30) -> dict:
    from apps.bots.models import Contact
    from apps.runtime.models import Message

    days, start, end, prev_start, prev_end = _period(days)
    base = DailyStat.objects.filter(bot=bot)
    current = base.filter(date__gte=start, date__lte=end)
    totals = _totals(current)
    previous = _totals(base.filter(date__gte=prev_start, date__lte=prev_end))
    since = timezone.now() - timedelta(days=days)
    incoming = Message.objects.filter(bot=bot, direction="in", created_at__gte=since, conversation__is_test=False)
    top_inputs = (incoming.filter(kind="text").exclude(text="").exclude(text__startswith="/")
                  .annotate(t=Lower("text")).values("t").annotate(count=Count("id")).order_by("-count")[:10])
    hourly = {r["h"]: r["c"] for r in incoming.annotate(h=ExtractHour("created_at")).values("h").annotate(c=Count("id"))}
    channels = {r["channel"]: r["c"] for r in Contact.objects.filter(bot=bot).exclude(channel="playground")
                .values("channel").annotate(c=Count("id"))}
    out = totals["messages_out"] or 1
    return {
        "period": {"days": days, "start": start.isoformat(), "end": end.isoformat()},
        "totals": totals,
        "change_percent": _delta(totals, previous),
        "series": _series(current, start, end),
        "rates": {
            "ai_share": round(totals["ai_replies"] / out * 100, 1),
            "lead_conversion": round(totals["leads"] / totals["conversations"] * 100, 1) if totals["conversations"] else 0.0,
            "unanswered_rate": round(totals["unanswered"] / totals["messages_in"] * 100, 1) if totals["messages_in"] else 0.0,
        },
        "top_questions": [{"text": r["t"][:200], "count": r["count"]} for r in top_inputs],
        "hourly": [{"hour": h, "messages": int(hourly.get(h, 0))} for h in range(24)],
        "contacts_by_channel": channels,
    }


def rule_based_insights(report: dict, language: str) -> dict:
    from apps.common.i18n import tr

    totals, rates = report["totals"], report["rates"]
    recs, problems, highlights = [], [], []
    if totals["messages_in"] == 0:
        problems.append(tr("No conversations in this period.", "За период не было диалогов.", language))
        recs.append({"title": tr("Promote your bot", "Продвигайте бота", language),
                     "detail": tr("Share the bot link in your channels and add the web widget to your site.",
                                  "Поделитесь ссылкой на бота в соцсетях и добавьте веб-виджет на сайт.", language),
                     "impact": "high"})
    else:
        highlights.append(tr(f"{totals['messages_in']} incoming messages and {totals['new_contacts']} new contacts.",
                             f"{totals['messages_in']} входящих сообщений и {totals['new_contacts']} новых контактов.",
                             language))
    if rates["unanswered_rate"] > 10:
        problems.append(tr(f"{rates['unanswered_rate']}% of messages were not understood.",
                           f"{rates['unanswered_rate']}% сообщений бот не понял.", language))
        recs.append({"title": tr("Enable AI answers", "Включите AI-ответы", language),
                     "detail": tr("Turn on 'AI answers unknown messages' and add FAQ to the knowledge base.",
                                  "Включите «AI отвечает на непонятные сообщения» и добавьте FAQ в базу знаний.",
                                  language), "impact": "high"})
    if totals["conversations"] and rates["lead_conversion"] < 5:
        recs.append({"title": tr("Ask for contacts earlier", "Просите контакты раньше", language),
                     "detail": tr("Add a lead form to the main menu and offer a bonus for leaving a phone number.",
                                  "Добавьте форму заявки в главное меню и предложите бонус за номер телефона.",
                                  language), "impact": "medium"})
    if totals["handoffs"]:
        highlights.append(tr(f"{totals['handoffs']} users asked for a human.",
                             f"{totals['handoffs']} пользователей позвали оператора.", language))
    recs.append({"title": tr("Review top questions", "Изучите популярные вопросы", language),
                 "detail": tr("Turn the most frequent questions into FAQ entries for instant answers.",
                              "Превратите частые вопросы в FAQ для мгновенных ответов.", language), "impact": "medium"})
    score = 50 + min(25, totals["messages_in"] // 20) - int(rates["unanswered_rate"] // 2) + int(rates["lead_conversion"])
    return {"summary": tr("Automatic report based on your bot statistics.",
                          "Автоматический отчёт по статистике бота.", language),
            "score": max(0, min(100, score)), "highlights": highlights, "problems": problems,
            "recommendations": recs[:5], "source": "rules"}


def ai_insights(bot, *, days: int, language: str, user=None) -> dict:
    from apps.ai.prompts import IDENTITY_RULE, INSIGHTS_PROMPT, LANGUAGE_NAMES
    from apps.ai.router import AIUnavailableError
    from apps.ai.services import json_validator, run_completion

    report = bot_report(bot, days)
    payload = {"bot": bot.name, "description": bot.description, "period_days": report["period"]["days"],
               "totals": report["totals"], "change_percent": report["change_percent"], "rates": report["rates"],
               "top_questions": report["top_questions"][:8],
               "busiest_hours": sorted(report["hourly"], key=lambda r: -r["messages"])[:3]}
    validator = json_validator(required=("summary", "recommendations"))
    try:
        result = run_completion(
            [{"role": "system", "content": INSIGHTS_PROMPT.format(language_name=LANGUAGE_NAMES[language])
              + "\n" + IDENTITY_RULE},
             {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            feature="insights", workspace=bot.workspace, bot=bot, user=user, temperature=0.4, max_tokens=2500,
            validator=validator,
        )
        data = result.parsed
        insights = {
            "summary": str(data.get("summary", ""))[:1500],
            "score": max(0, min(100, int(data.get("score") or 0))) if str(data.get("score", "")).isdigit() else None,
            "highlights": [str(x)[:300] for x in data.get("highlights") or []][:5],
            "problems": [str(x)[:300] for x in data.get("problems") or []][:5],
            "recommendations": [
                {"title": str(r.get("title", ""))[:120], "detail": str(r.get("detail", ""))[:600],
                 "impact": r.get("impact") if r.get("impact") in ("high", "medium", "low") else "medium"}
                for r in data.get("recommendations") or [] if isinstance(r, dict)
            ][:6],
            "source": "ai",
        }
    except AIUnavailableError:
        insights = rule_based_insights(report, language)
    return {"report": report, "insights": insights}


def ai_usage(workspace, days: int = 30) -> dict:
    from apps.ai.models import AIRequestLog

    days, start, end, _, _ = _period(days)
    qs = AIRequestLog.objects.filter(workspace=workspace, created_at__date__gte=start)
    by_feature = list(qs.values("feature").annotate(requests=Count("id"),
                                                    tokens=Sum(F("prompt_tokens") + F("completion_tokens")))
                      .order_by("-requests"))
    return {
        "period": {"days": days, "start": start.isoformat(), "end": end.isoformat()},
        "requests": qs.count(),
        "successful": qs.filter(status="success").count(),
        "by_feature": [{"feature": r["feature"], "requests": r["requests"], "tokens": int(r["tokens"] or 0)}
                       for r in by_feature],
    }
