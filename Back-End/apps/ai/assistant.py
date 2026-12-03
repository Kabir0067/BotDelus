"""BotDelus AI assistant (guide, tutor, ideas, copywriter, analyst) with offline fallback and streaming."""
from __future__ import annotations

import json
import logging
from collections.abc import Iterator

from django.db.models import F
from django.utils import timezone

from apps.common.i18n import L, localized
from apps.common.text import truncate

from .models import AssistantMessage, AssistantThread
from .prompts import FALLBACK_GENERIC, FALLBACK_NOTICE, GUIDE_FAQ, MODE_SUGGESTIONS, assistant_system_prompt
from .router import AIResult, AIUnavailableError, router
from .services import check_user_daily_cap, log_request, run_completion

logger = logging.getLogger("botdelus.ai")
HISTORY_LIMIT = 14


def user_context(user, workspace) -> str:
    lines = [f"Name: {user.display_name}"]
    if workspace is not None:
        try:
            from apps.billing.services import get_plan
            from apps.bots.models import Bot

            bots = list(Bot.objects.alive().filter(workspace=workspace).order_by("-updated_at")[:8])
            lines.append(f"Workspace: {workspace.name}; plan: {get_plan(workspace).code}")
            if bots:
                lines.append("Bots: " + "; ".join(
                    f"{b.name} (status={b.status}, telegram={'connected' if b.telegram_bot_id else 'not connected'}, "
                    f"published={'yes' if b.published_version_id else 'no'})" for b in bots))
            else:
                lines.append("Bots: none yet — suggest the Magic AI builder.")
        except Exception:  # pragma: no cover
            logger.debug("Could not build assistant user context", exc_info=True)
    return "\n".join(lines)


def extra_context(thread: AssistantThread) -> str:
    ctx = thread.context or {}
    parts = []
    if ctx.get("lesson_id"):
        from apps.academy.models import Lesson

        lesson = Lesson.objects.filter(pk=ctx["lesson_id"]).first()
        if lesson:
            parts.append(f"Current lesson: {localized(lesson.title, thread.language)}\n"
                         f"{truncate(localized(lesson.content, thread.language), 5000)}")
    if ctx.get("bot_id") and thread.workspace_id:
        from apps.bots.models import Bot

        bot = Bot.objects.alive().filter(pk=ctx["bot_id"], workspace_id=thread.workspace_id).first()
        if bot:
            parts.append(f"Bot being discussed: {bot.name}. Description: {bot.description or '-'}. "
                         f"AI instructions: {truncate(bot.system_prompt, 800) or '-'}. "
                         f"Knowledge sources: {bot.knowledge_sources.count()}, FAQ: {bot.faq_entries.count()}.")
    return "\n\n".join(parts)


def build_messages(thread: AssistantThread, user, content: str) -> list[dict]:
    system = assistant_system_prompt(thread.mode, thread.language, user_context(user, thread.workspace),
                                     extra_context(thread))
    history = list(thread.messages.order_by("-created_at")[:HISTORY_LIMIT])[::-1]
    return ([{"role": "system", "content": system}]
            + [{"role": m.role, "content": m.content} for m in history]
            + [{"role": "user", "content": content}])


def offline_answer(content: str, language: str) -> str:
    text = content.lower()
    best, best_score = None, 0
    for keywords, en, ru in GUIDE_FAQ:
        score = sum(1 for kw in keywords if kw in text)
        if score > best_score:
            best, best_score = (en, ru), score
    notice = FALLBACK_NOTICE.get(language, FALLBACK_NOTICE["en"])
    if best:
        return f"{notice}\n\n{localized(L(best[0], best[1]), language)}"
    return FALLBACK_GENERIC.get(language, FALLBACK_GENERIC["en"])


def _suggestions(thread: AssistantThread) -> list[str]:
    if thread.message_count > 2:
        return []
    bucket = MODE_SUGGESTIONS.get(thread.mode, MODE_SUGGESTIONS["guide"])
    return bucket.get(thread.language) or bucket["en"]


def _touch(thread: AssistantThread, content: str, added: int):
    fields = {"message_count": F("message_count") + added, "last_message_at": timezone.now()}
    if not thread.title:
        thread.title = truncate(content.strip().splitlines()[0] if content.strip() else "Chat", 80)
        fields["title"] = thread.title
    AssistantThread.objects.filter(pk=thread.pk).update(**fields)
    thread.refresh_from_db(fields=["message_count", "last_message_at", "title"])


def _save_answer(thread, text: str, result: AIResult | None, fallback: bool) -> AssistantMessage:
    return AssistantMessage.objects.create(
        thread=thread, role=AssistantMessage.Role.ASSISTANT, content=text,
        provider="botdelus" if result else "", model_id=result.model if result else "",
        tokens=(result.prompt_tokens + result.completion_tokens) if result else 0, is_fallback=fallback,
        suggestions=_suggestions(thread),
    )


def send_message(thread: AssistantThread, user, content: str) -> tuple[AssistantMessage, AssistantMessage]:
    messages = build_messages(thread, user, content)
    user_message = AssistantMessage.objects.create(thread=thread, role=AssistantMessage.Role.USER, content=content)
    try:
        result = run_completion(messages, feature=f"assistant:{thread.mode}", workspace=thread.workspace, user=user,
                                temperature=0.5, max_tokens=1600)
        answer = _save_answer(thread, result.text, result, False)
    except AIUnavailableError:
        answer = _save_answer(thread, offline_answer(content, thread.language), None, True)
    _touch(thread, content, 2)
    return user_message, answer


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def stream_message(thread: AssistantThread, user, content: str) -> Iterator[str]:
    check_user_daily_cap(user)
    messages = build_messages(thread, user, content)
    user_message = AssistantMessage.objects.create(thread=thread, role=AssistantMessage.Role.USER, content=content)
    yield _sse("meta", {"thread_id": str(thread.pk), "user_message_id": str(user_message.pk)})
    for kind, payload in router.stream(messages, temperature=0.5, max_tokens=1600):
        if kind == "delta":
            yield _sse("delta", {"text": payload})
        elif kind == "done":
            log_request(feature=f"assistant:{thread.mode}", result=payload, workspace=thread.workspace, user=user)
            answer = _save_answer(thread, payload.text, payload, False)
            _touch(thread, content, 2)
            yield _sse("done", {"message_id": str(answer.pk), "content": answer.content,
                                "suggestions": answer.suggestions, "partial": payload.partial})
            return
        else:
            log_request(feature=f"assistant:{thread.mode}", error=payload, workspace=thread.workspace, user=user)
            text = offline_answer(content, thread.language)
            answer = _save_answer(thread, text, None, True)
            _touch(thread, content, 2)
            yield _sse("delta", {"text": text})
            yield _sse("done", {"message_id": str(answer.pk), "content": text, "suggestions": answer.suggestions,
                                "fallback": True})
            return
