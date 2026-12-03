"""High-level AI entry points: logging, quotas, per-user caps, JSON validation."""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.common.exceptions import AppError
from apps.common.text import extract_json

from .models import AIRequestLog
from .router import AIResult, AIUnavailableError, router

logger = logging.getLogger("botdelus.ai")


def log_request(*, feature: str, result: AIResult | None = None, error: AIUnavailableError | Exception | None = None,
                workspace=None, user=None, bot=None):
    try:
        if result is not None:
            AIRequestLog.objects.create(
                workspace=workspace, user=user if getattr(user, "pk", None) else None, bot=bot, feature=feature,
                provider=result.provider, model_id=result.model, status=AIRequestLog.Status.SUCCESS,
                attempts=result.attempts, prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens, latency_ms=result.latency_ms, trace=result.trace,
            )
        else:
            AIRequestLog.objects.create(
                workspace=workspace, user=user if getattr(user, "pk", None) else None, bot=bot, feature=feature,
                status=AIRequestLog.Status.FAILED, attempts=len(getattr(error, "trace", []) or []) or 1,
                error=str(getattr(error, "reason", error))[:500], trace=getattr(error, "trace", []) or [],
            )
    except Exception:  # pragma: no cover
        logger.exception("Failed to log AI request")


def check_user_daily_cap(user):
    if not getattr(user, "pk", None) or user.is_staff:
        return
    key = f"ai:user-day:{user.pk}:{timezone.localdate():%Y%m%d}"
    try:
        used = cache.incr(key)
    except ValueError:
        cache.set(key, 1, 86400)
        used = 1
    if used > settings.AI_USER_DAILY_LIMIT:
        raise AppError("ai.daily_limit", 429, limit=settings.AI_USER_DAILY_LIMIT)


def run_completion(messages: list[dict], *, feature: str, workspace=None, user=None, bot=None,
                   max_tokens: int | None = None, temperature: float = 0.4, strategy: str = "quality",
                   validator: Callable[[str], Any] | None = None, user_cap: bool = True,
                   raise_app_error: bool = False, vision: bool = False) -> AIResult:
    """Call the platform router and log the outcome. Raises AIUnavailableError (or AppError)."""
    if user_cap and user is not None:
        check_user_daily_cap(user)
    try:
        result = router.complete(messages, max_tokens=max_tokens, temperature=temperature, strategy=strategy,
                                 validator=validator, vision=vision)
    except AIUnavailableError as exc:
        log_request(feature=feature, error=exc, workspace=workspace, user=user, bot=bot)
        if raise_app_error:
            raise AppError("ai.unavailable" if exc.reason != "not_configured" else "ai.not_configured", 503) from exc
        raise
    log_request(feature=feature, result=result, workspace=workspace, user=user, bot=bot)
    return result


def json_validator(*, required: tuple[str, ...] = (), list_key: str | None = None, min_items: int = 1):
    def validate(text: str) -> dict:
        data = extract_json(text)
        if list_key and isinstance(data, list):
            data = {list_key: data}
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")
        for key in required:
            if key not in data:
                raise ValueError(f"Missing key: {key}")
        if list_key:
            items = data.get(list_key)
            if not isinstance(items, list) or len(items) < min_items:
                raise ValueError(f"'{list_key}' must contain at least {min_items} items")
        return data

    return validate


def platform_status() -> dict:
    from .router import provider_configs, ranked_candidates

    configs = provider_configs()
    return {
        "enabled": bool(configs),
        "providers": sorted(configs),
        "models_available": len(ranked_candidates()) if configs else 0,
    }
