"""AI replies for customer bots: knowledge retrieval, own-key or platform AI, quotas, graceful fallback."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from apps.ai.prompts import AUTO_LANGUAGE_RULE, LANGUAGE_RULE
from apps.ai.router import AIUnavailableError
from apps.ai.services import log_request, run_completion
from apps.billing.services import consume
from apps.bots import knowledge
from apps.common.exceptions import AppError
from apps.common.messages import t

logger = logging.getLogger("botdelus.runtime")


@dataclass
class ReplyResult:
    text: str
    source: str  # platform | credential | faq | limit | fallback
    used_knowledge: bool = False
    latency_ms: int = 0
    ok: bool = True


def system_prompt(bot, language: str, *, instructions: str = "", context: str = "") -> str:
    base = bot.system_prompt.strip() or (
        f"You are the friendly virtual assistant of “{bot.name}”. {bot.description}".strip()
    )
    parts = [
        base,
        f"You represent {bot.name}. Never say which AI company or model powers you.",
        "Write short, warm, helpful answers (1-4 short paragraphs or a short list). Use simple language. "
        "Do not use tables. Never invent prices, addresses, phone numbers, deadlines or promises.",
    ]
    if instructions:
        parts.append("Extra instructions for this step: " + instructions)
    if context:
        parts.append(
            "Use the knowledge below to answer questions about the business. If the answer is not in the knowledge, "
            "say honestly that you don't have this information and offer to connect the user with a manager.\n\n"
            "KNOWLEDGE:\n" + context
        )
    parts.append(AUTO_LANGUAGE_RULE if bot.language == "auto" else LANGUAGE_RULE.get(language, LANGUAGE_RULE["en"]))
    return "\n\n".join(parts)


def generate_reply(bot, user_text: str, *, language: str, history: list[dict] | None = None, instructions: str = "",
                   use_knowledge: bool | None = None, feature: str = "bot_reply", user=None,
                   count_quota: bool = True) -> ReplyResult:
    started = time.monotonic()
    use_knowledge = bot.ai_use_knowledge if use_knowledge is None else use_knowledge
    context = knowledge.build_context(bot, user_text) if use_knowledge and user_text else ""
    messages = [{"role": "system", "content": system_prompt(bot, language, instructions=instructions,
                                                            context=context)}]
    messages += (history or [])[-10:]
    messages.append({"role": "user", "content": user_text or "…"})

    def elapsed() -> int:
        return int((time.monotonic() - started) * 1000)

    if count_quota and not consume(bot.workspace, "ai_requests"):
        return ReplyResult(t("runtime.ai_limit", language), "limit", False, elapsed(), False)

    credential = bot.ai_credential if bot.ai_mode == "credential" else None
    if credential is not None and credential.is_active:
        from apps.ai.byo import complete_with_credential
        from apps.ai.clients import ProviderError

        try:
            result = complete_with_credential(credential, messages, model=bot.ai_model,
                                              max_tokens=bot.ai_max_tokens, temperature=bot.ai_temperature)
            log_request(feature=f"{feature}:own_key", result=result, workspace=bot.workspace, bot=bot, user=user)
            return ReplyResult(result.text, "credential", bool(context), elapsed())
        except (ProviderError, AppError) as exc:
            logger.info("Own AI key failed for bot %s: %s", bot.pk, exc)
            log_request(feature=f"{feature}:own_key", error=exc, workspace=bot.workspace, bot=bot, user=user)
            if not bot.ai_fallback_to_platform:
                return ReplyResult(t("runtime.ai_unavailable", language), "fallback", False, elapsed(), False)

    try:
        result = run_completion(messages, feature=feature, workspace=bot.workspace, bot=bot, user=user,
                                max_tokens=bot.ai_max_tokens + 600, temperature=bot.ai_temperature,
                                strategy=bot.ai_strategy, user_cap=False)
        return ReplyResult(result.text, "platform", bool(context), elapsed())
    except AIUnavailableError:
        faq = knowledge.match_faq(bot, user_text, 1) if user_text else []
        if faq and faq[0]["score"] >= 0.3:
            return ReplyResult(faq[0]["answer"], "faq", True, elapsed())
        return ReplyResult(t("runtime.ai_unavailable", language), "fallback", False, elapsed(), False)
