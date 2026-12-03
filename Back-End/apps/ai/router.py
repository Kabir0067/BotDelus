"""Platform AI router — never gives up on the first failure.

Models from every configured provider (Groq, OpenRouter) are merged into one list
ordered by strength. Each request walks down the list: rate-limited keys/models
cool down, retired models are disabled, transient errors back off exponentially,
and the next strongest model answers. Multiple API keys per provider rotate.
"""
from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db.models import F, Q
from django.utils import timezone

from .catalog import CANDIDATES_CACHE_KEY, SEED_MODELS, invalidate_candidates, seed_models
from .clients import ProviderError, extract_openai, openai_chat, openai_stream

logger = logging.getLogger("botdelus.ai")

PROVIDER_BONUS = {"groq": 1, "gemini": 1, "openrouter": 0}
RETRY_SAME_MODEL = {"auth", "payment"}


@dataclass
class ProviderConfig:
    code: str
    base_url: str
    keys: list[str]
    headers: dict


@dataclass
class Candidate:
    provider: str
    model_id: str
    score: int
    speed: int
    context_window: int
    vision: bool = False
    health: int = 0


@dataclass
class AIResult:
    text: str
    provider: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    attempts: int = 1
    trace: list = field(default_factory=list)
    parsed: Any = None
    partial: bool = False


class AIUnavailableError(Exception):
    def __init__(self, trace: list | None = None, reason: str = "all_models_failed"):
        super().__init__(reason)
        self.trace = trace or []
        self.reason = reason


def provider_configs() -> dict[str, ProviderConfig]:
    configs = {}
    if settings.GROQ_API_KEYS:
        configs["groq"] = ProviderConfig("groq", settings.GROQ_BASE_URL, list(settings.GROQ_API_KEYS), {})
    if settings.GEMINI_API_KEYS:
        configs["gemini"] = ProviderConfig("gemini", settings.GEMINI_BASE_URL, list(settings.GEMINI_API_KEYS), {})
    if settings.OPENROUTER_API_KEYS:
        configs["openrouter"] = ProviderConfig(
            "openrouter", settings.OPENROUTER_BASE_URL, list(settings.OPENROUTER_API_KEYS),
            {"HTTP-Referer": settings.OPENROUTER_SITE_URL, "X-Title": settings.OPENROUTER_APP_NAME},
        )
    return configs


def is_configured() -> bool:
    return bool(provider_configs())


def _h(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:16]


def _cd(kind: str, *parts: str) -> str:
    return f"ai:cd:{kind}:" + ":".join(parts)


def _cooling(key: str) -> bool:
    until = cache.get(key)
    return bool(until and until > time.time())


def _cool(key: str, seconds: float):
    if seconds and seconds > 0:
        cache.set(key, time.time() + seconds, int(seconds) + 1)


def _content_len(content) -> int:
    """Characters of text in a message; images count as a fixed budget (they are not text tokens)."""
    if isinstance(content, list):
        return sum(len(part.get("text") or "") if part.get("type") == "text" else 2400 for part in content
                   if isinstance(part, dict))
    return len(content or "")


def estimate_tokens(messages: list[dict]) -> int:
    return sum(_content_len(m.get("content")) for m in messages) // 3 + 8 * len(messages)


def trim_messages(messages: list[dict], max_chars: int | None = None) -> list[dict]:
    """Keep system prompts and the newest turns within the input budget."""
    max_chars = max_chars or settings.AI_MAX_INPUT_CHARS
    system = [m for m in messages if m["role"] == "system"]
    rest = [m for m in messages if m["role"] != "system"]
    budget = max_chars - sum(_content_len(m["content"]) for m in system)
    kept: list[dict] = []
    for message in reversed(rest):
        content = message["content"]
        size = _content_len(content)
        if size > budget:
            if not kept:
                kept.append(message if isinstance(content, list) else {**message, "content": content[-max(500, budget):]})
            break
        kept.append(message)
        budget -= size
    return system + list(reversed(kept))


_refreshing = threading.Lock()


def refresh_catalog_in_background() -> None:
    """Keep the model list fresh without Celery: at most once per AI_MODEL_SYNC_HOURS, in a background thread.

    Providers retire and launch free models often; a stale list wastes attempts on models that no longer exist.
    """
    if getattr(settings, "TESTING", False):
        return
    if not cache.add("ai:catalog:refresh-lock", 1, max(1, settings.AI_MODEL_SYNC_HOURS) * 3600):
        return

    def run():
        if not _refreshing.acquire(blocking=False):
            return
        try:
            from django.db import close_old_connections

            from .catalog import sync_all

            sync_all()
            close_old_connections()
        except Exception:  # pragma: no cover - network
            logger.warning("Background model catalogue refresh failed", exc_info=True)
        finally:
            _refreshing.release()

    threading.Thread(target=run, name="ai-catalog-refresh", daemon=True).start()


def _health(successes: int, failures: int) -> int:
    """Self-learning ranking: proven models move up, models that keep failing sink (they still stay as a fallback)."""
    if successes == 0 and failures == 0:
        return 0
    rate = successes / (successes + failures)
    return round((rate - 0.5) * 8) if successes + failures >= 3 else (1 if successes else -3)


def load_candidates() -> list[Candidate]:
    rows = cache.get(CANDIDATES_CACHE_KEY)
    if rows is None:
        rows = []
        try:
            from .models import AIModel

            query = (AIModel.objects.filter(is_enabled=True, is_available=True, is_free=True)
                     .filter(Q(blocked_until__isnull=True) | Q(blocked_until__lte=timezone.now())))
            fields = ("provider", "model_id", "score", "speed", "context_window", "supports_vision",
                      "success_count", "failure_count")
            rows = [(*row[:6], _health(row[6], row[7])) for row in query.values_list(*fields)]
            if not rows and not AIModel.objects.exists():
                seed_models()
                rows = [(*row[:6], _health(row[6], row[7])) for row in query.values_list(*fields)]
        except Exception:  # DB not ready (e.g. before migrate)
            logger.warning("AI catalogue unavailable, using built-in seeds", exc_info=True)
        if not rows:
            rows = [(p, m, s, sp, c, p == "gemini", 0) for p, m, _, s, sp, c in SEED_MODELS]
        cache.set(CANDIDATES_CACHE_KEY, rows, 60)
    return [Candidate(*row) for row in rows]


def ranked_candidates(strategy: str = "quality", min_context: int = 0,
                      providers: list[str] | None = None, vision: bool = False) -> list[Candidate]:
    configs = provider_configs()
    excluded = {x.lower() for x in settings.AI_EXCLUDED_MODELS}
    candidates = [
        c for c in load_candidates()
        if c.provider in configs
        and (not providers or c.provider in providers)
        and c.model_id.lower() not in excluded
        and f"{c.provider}:{c.model_id}".lower() not in excluded
        and (not min_context or c.context_window >= min_context)
        and (not vision or c.vision)
    ]
    if strategy == "fast":
        def fast_key(c):
            return (c.score < 60, -(c.speed + c.health * 3), -c.score)

        candidates.sort(key=fast_key)
    else:
        candidates.sort(key=lambda c: (-(c.score + PROVIDER_BONUS.get(c.provider, 0) + c.health), -c.speed))
    pinned = [p.lower() for p in settings.AI_PINNED_MODELS]
    if pinned:
        def pin_rank(c):
            ident = f"{c.provider}:{c.model_id}".lower()
            return pinned.index(ident) if ident in pinned else len(pinned)

        candidates.sort(key=pin_rank)
    return candidates


def _request_max_tokens(cand: Candidate, max_tokens: int) -> int:
    """Reasoning models (Gemini 2.5+/3.x, GPT-OSS, Qwen3, DeepSeek-R1, Nemotron) spend tokens thinking first."""
    mid = cand.model_id.lower()
    if cand.provider == "gemini" or any(tok in mid for tok in ("gpt-oss", "qwen3", "deepseek-r1", "reasoning", "nemotron")):
        return max(max_tokens, 1024)
    return max_tokens


class AIRouter:
    # ------------------------------------------------------------------ bookkeeping
    def _rr(self, provider: str) -> int:
        key = f"ai:rr:{provider}"
        try:
            return cache.incr(key)
        except ValueError:
            cache.set(key, 0, None)
            return 0

    def _keys(self, cfg: ProviderConfig, cand: Candidate) -> list[str]:
        if len(cfg.keys) > 1:
            start = self._rr(cfg.code) % len(cfg.keys)
            ordered = cfg.keys[start:] + cfg.keys[:start]
        else:
            ordered = list(cfg.keys)
        model_hash = _h(cand.model_id)
        return [
            k for k in ordered
            if not _cooling(_cd("k", cfg.code, _h(k))) and not _cooling(_cd("mk", cfg.code, model_hash, _h(k)))
        ]

    def _on_error(self, cfg: ProviderConfig, cand: Candidate, key: str, err: ProviderError):
        model_hash = _h(cand.model_id)
        if err.scope == "key":
            _cool(_cd("k", cfg.code, _h(key)), err.cooldown)
        elif err.scope == "model_key":
            _cool(_cd("mk", cfg.code, model_hash, _h(key)), err.cooldown)
        elif err.scope == "model":
            cooldown = err.cooldown
            if err.kind in {"server", "timeout", "network", "empty"}:
                fail_key = f"ai:fails:{cfg.code}:{model_hash}"
                try:
                    failures = cache.incr(fail_key)
                except ValueError:
                    cache.set(fail_key, 1, 900)
                    failures = 1
                cooldown = min(1800, max(120, err.cooldown) * (2 ** max(0, failures - 1)))
            _cool(_cd("m", cfg.code, model_hash), cooldown)
        self._record(cand, success=False, error=f"{err.kind}: {err.message}", disable=err.kind == "not_found")
        if err.cooldown >= 3600 and err.scope in {"model", "model_key"} and len(cfg.keys) == 1 and err.kind != "not_found":
            self._block(cand, err.cooldown)

    def _block(self, cand: Candidate, seconds: int):
        """Remember in the DB (survives restarts) that a model is out of quota on our only key."""
        try:
            from datetime import timedelta

            from .models import AIModel

            AIModel.objects.filter(provider=cand.provider, model_id=cand.model_id).update(
                blocked_until=timezone.now() + timedelta(seconds=seconds))
            invalidate_candidates()
        except Exception:  # pragma: no cover - bookkeeping must never break answers
            logger.debug("Could not block model", exc_info=True)

    def _record(self, cand: Candidate, *, success: bool, latency_ms: int = 0, error: str = "", disable: bool = False):
        try:
            from .models import AIModel

            query = AIModel.objects.filter(provider=cand.provider, model_id=cand.model_id)
            now = timezone.now()
            if success:
                cache.delete(f"ai:fails:{cand.provider}:{_h(cand.model_id)}")
                query.update(success_count=F("success_count") + 1, last_success_at=now,
                             avg_latency_ms=(F("avg_latency_ms") * 4 + latency_ms) / 5)
            else:
                fields = {"failure_count": F("failure_count") + 1, "last_failure_at": now, "last_error": error[:500]}
                if disable:
                    fields["is_available"] = False
                query.update(**fields)
                if disable:
                    invalidate_candidates()
        except Exception:  # pragma: no cover - stats must never break answers
            logger.debug("Could not record model stats", exc_info=True)

    def _prepare(self, messages, max_tokens, strategy, providers, vision=False):
        configs = provider_configs()
        if not configs:
            raise AIUnavailableError([], "not_configured")
        refresh_catalog_in_background()
        messages = trim_messages(messages)
        max_tokens = max_tokens or settings.AI_DEFAULT_MAX_TOKENS
        estimated = estimate_tokens(messages)
        candidates = ranked_candidates(strategy, estimated + max_tokens, providers, vision)
        if not candidates:
            candidates = ranked_candidates(strategy, 0, providers, vision)
        return configs, messages, max_tokens, estimated, candidates

    # ------------------------------------------------------------------ public API
    def complete(self, messages: list[dict], *, max_tokens: int | None = None, temperature: float = 0.4,
                 strategy: str = "quality", validator: Callable[[str], Any] | None = None,
                 providers: list[str] | None = None, budget_seconds: float | None = None,
                 max_attempts: int | None = None, vision: bool = False) -> AIResult:
        configs, messages, max_tokens, estimated, candidates = self._prepare(messages, max_tokens, strategy, providers,
                                                                             vision)
        deadline = time.monotonic() + (budget_seconds or settings.AI_TOTAL_BUDGET_SECONDS)
        limit = max_attempts or settings.AI_MAX_ATTEMPTS
        trace: list[dict] = []
        attempts = 0
        began = time.monotonic()
        for cand in candidates:
            if attempts >= limit or time.monotonic() >= deadline:
                break
            cfg = configs[cand.provider]
            if _cooling(_cd("m", cfg.code, _h(cand.model_id))):
                continue
            for key in self._keys(cfg, cand):
                if attempts >= limit or time.monotonic() >= deadline:
                    break
                attempts += 1
                started = time.monotonic()
                payload = {"model": cand.model_id, "messages": messages, "temperature": temperature,
                           "max_tokens": _request_max_tokens(cand, max_tokens)}
                try:
                    timeout = max(5.0, min(settings.AI_REQUEST_TIMEOUT, deadline - time.monotonic()))
                    data = openai_chat(cfg.base_url, key, payload, cfg.headers, timeout=timeout)
                    text, prompt_tokens, completion_tokens = extract_openai(data)
                    if not text.strip():
                        raise ProviderError("empty", "Empty completion", 200, 20, "model")
                    parsed = validator(text) if validator else None
                except ProviderError as err:
                    trace.append(self._trace(cand, err.kind, started, err.status, err.message))
                    self._on_error(cfg, cand, key, err)
                    if err.kind in RETRY_SAME_MODEL or (err.kind == "rate_limit" and err.scope != "model"):
                        continue
                    break
                except (ValueError, TypeError, KeyError) as err:
                    trace.append(self._trace(cand, "invalid_output", started, 200, str(err)))
                    self._record(cand, success=False, error=f"invalid_output: {err}")
                    break
                latency = int((time.monotonic() - started) * 1000)
                trace.append(self._trace(cand, "ok", started, 200))
                self._record(cand, success=True, latency_ms=latency)
                return AIResult(
                    text=text.strip(), provider=cand.provider, model=cand.model_id,
                    prompt_tokens=prompt_tokens or estimated, completion_tokens=completion_tokens or len(text) // 3,
                    latency_ms=int((time.monotonic() - began) * 1000), attempts=attempts, trace=trace[-30:],
                    parsed=parsed,
                )
        logger.warning("All AI models failed after %s attempts", attempts)
        raise AIUnavailableError(trace[-30:])

    def stream(self, messages: list[dict], *, max_tokens: int | None = None, temperature: float = 0.5,
               strategy: str = "quality", providers: list[str] | None = None) -> Iterator[tuple[str, Any]]:
        """Yield ("delta", text)… then ("done", AIResult) or ("error", AIUnavailableError)."""
        try:
            configs, messages, max_tokens, estimated, candidates = self._prepare(messages, max_tokens, strategy,
                                                                                 providers)
        except AIUnavailableError as exc:
            yield "error", exc
            return
        deadline = time.monotonic() + settings.AI_TOTAL_BUDGET_SECONDS
        trace: list[dict] = []
        attempts = 0
        began = time.monotonic()
        for cand in candidates:
            if attempts >= settings.AI_MAX_ATTEMPTS or time.monotonic() >= deadline:
                break
            cfg = configs[cand.provider]
            if _cooling(_cd("m", cfg.code, _h(cand.model_id))):
                continue
            for key in self._keys(cfg, cand):
                attempts += 1
                started = time.monotonic()
                produced: list[str] = []
                payload = {"model": cand.model_id, "messages": messages,
                           "max_tokens": _request_max_tokens(cand, max_tokens),
                           "temperature": temperature}
                try:
                    for delta in openai_stream(cfg.base_url, key, payload, cfg.headers):
                        produced.append(delta)
                        yield "delta", delta
                    if not "".join(produced).strip():
                        raise ProviderError("empty", "Empty completion", 200, 20, "model")
                except ProviderError as err:
                    trace.append(self._trace(cand, err.kind, started, err.status, err.message))
                    self._on_error(cfg, cand, key, err)
                    if produced:  # cannot switch models mid-answer
                        yield "done", AIResult("".join(produced), cand.provider, cand.model_id, estimated,
                                               len("".join(produced)) // 3, int((time.monotonic() - began) * 1000),
                                               attempts, trace, partial=True)
                        return
                    if err.kind in RETRY_SAME_MODEL or (err.kind == "rate_limit" and err.scope != "model"):
                        continue
                    break
                text = "".join(produced).strip()
                trace.append(self._trace(cand, "ok", started, 200))
                self._record(cand, success=True, latency_ms=int((time.monotonic() - started) * 1000))
                yield "done", AIResult(text, cand.provider, cand.model_id, estimated, len(text) // 3,
                                       int((time.monotonic() - began) * 1000), attempts, trace[-30:])
                return
        yield "error", AIUnavailableError(trace[-30:])

    @staticmethod
    def _trace(cand: Candidate, outcome: str, started: float, status: int = 0, error: str = "") -> dict:
        entry = {"provider": cand.provider, "model": cand.model_id, "outcome": outcome, "status": status,
                 "ms": int((time.monotonic() - started) * 1000)}
        if error:
            entry["error"] = error[:160]
        return entry


router = AIRouter()


def provider_health() -> list[dict]:
    """Snapshot for staff dashboards."""
    configs = provider_configs()
    result = []
    for code in ("groq", "openrouter", "gemini"):
        cfg = configs.get(code)
        keys = cfg.keys if cfg else []
        result.append({
            "provider": code,
            "configured": bool(cfg),
            "keys": len(keys),
            "keys_cooling_down": sum(1 for k in keys if _cooling(_cd("k", code, _h(k)))),
            "models": sum(1 for c in load_candidates() if c.provider == code),
        })
    return result


def model_is_cooling(provider: str, model_id: str) -> bool:
    return _cooling(_cd("m", provider, _h(model_id)))
