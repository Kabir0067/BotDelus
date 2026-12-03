"""Low-level HTTP clients for OpenAI-compatible and Anthropic APIs + error classification."""
from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Iterator

import httpx
from django.conf import settings

from apps.common.text import strip_reasoning

_client: httpx.Client | None = None
_lock = threading.Lock()


def get_http_client() -> httpx.Client:
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                _client = httpx.Client(
                    timeout=httpx.Timeout(settings.AI_REQUEST_TIMEOUT, connect=settings.AI_CONNECT_TIMEOUT),
                    limits=httpx.Limits(max_connections=200, max_keepalive_connections=40),
                    headers={"User-Agent": "BotDelus/1.0"},
                )
    return _client


def set_http_client(client: httpx.Client | None):
    """Swap the shared client (used by tests with httpx.MockTransport)."""
    global _client
    _client = client


class ProviderError(Exception):
    """kind: rate_limit | auth | payment | not_found | context | bad_request | rejected | server | timeout |
    network | empty | invalid_output"""

    def __init__(self, kind: str, message: str = "", status: int = 0, cooldown: float = 0, scope: str = "model"):
        super().__init__(message or kind)
        self.kind = kind
        self.message = (message or kind)[:400]
        self.status = status
        self.cooldown = cooldown
        self.scope = scope  # model | key | model_key | none


_DURATION = re.compile(r"(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m(?!s))?(?:(\d+(?:\.\d+)?)s)?(?:(\d+(?:\.\d+)?)ms)?$")


def _parse_duration(value: str) -> float | None:
    value = (value or "").strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        pass
    match = _DURATION.match(value)
    if not match or not any(match.groups()):
        return None
    h, m, s, ms = (float(x) if x else 0.0 for x in match.groups())
    return h * 3600 + m * 60 + s + ms / 1000


def parse_retry_after(headers) -> float | None:
    for name in ("retry-after", "x-ratelimit-reset-requests", "x-ratelimit-reset-tokens"):
        seconds = _parse_duration(headers.get(name, "")) if headers else None
        if seconds:
            return min(seconds, 24 * 3600)
    reset = headers.get("x-ratelimit-reset") if headers else None
    if reset:
        try:
            value = float(reset)
            if value > 1e12:
                value = value / 1000 - time.time()
            elif value > 1e9:
                value = value - time.time()
            if value > 0:
                return min(value, 24 * 3600)
        except ValueError:
            pass
    return None


def classify_error(status: int, text: str, headers=None) -> ProviderError:
    low = (text or "").lower()
    retry = parse_retry_after(headers or {})
    snippet = (text or "")[:300]
    daily = any(s in low for s in ("per day", "per-day", "daily", "(tpd)", "(rpd)", "requests per day",
                                   "tokens per day", "free-models-per-day", "quota exceeded"))
    body_retry = re.search(r'"retrydelay":\s*"(\d+)(?:\.\d+)?s"', low)  # Gemini puts it in the JSON body
    if body_retry and not retry:
        retry = int(body_retry.group(1))
    if status == 429 and "limit: 0" in low:
        # the model has no free quota on this key (e.g. Gemini Pro on the free tier) — stop trying it for 12 h
        return ProviderError("rate_limit", snippet, status, 12 * 3600, "model_key")
    if status == 429 and "perday" in low:
        return ProviderError("rate_limit", snippet, status, max(retry or 0, 3600), "model_key")
    if status == 429 or "rate limit" in low or "rate_limit" in low or "too many requests" in low:
        scope = "key" if "free-models-per-day" in low or "per-day" in low else "model_key"
        return ProviderError("rate_limit", snippet, status, retry or (3600 if daily else 30), scope)
    if status == 413 or "request too large" in low:
        if "per minute" in low or "(tpm)" in low:
            return ProviderError("rate_limit", snippet, status, retry or 60, "model_key")
        return ProviderError("context", snippet, status, 0, "none")
    if any(s in low for s in ("context length", "context_length", "maximum context", "too many tokens",
                              "reduce the length", "prompt is too long", "context window")):
        return ProviderError("context", snippet, status, 0, "none")
    if status == 402 or "insufficient credit" in low or "payment required" in low or "insufficient_quota" in low:
        return ProviderError("payment", snippet, status, 3600, "key")
    if status == 403 and any(s in low for s in ("moderation", "flagged", "safety")):
        return ProviderError("rejected", snippet, status, 0, "none")
    if status == 403 and "terms" in low:
        return ProviderError("not_found", snippet, status, 6 * 3600, "model")
    if status in (401, 403) or "invalid api key" in low or "invalid_api_key" in low or "unauthorized" in low:
        return ProviderError("auth", snippet, status, 1800, "key")
    if status == 404 or any(s in low for s in ("model_not_found", "does not exist", "decommissioned", "no endpoints",
                                               "not a valid model", "unknown model", "model not found",
                                               "is not available", "deprecated", "no allowed providers")):
        return ProviderError("not_found", snippet, status, 6 * 3600, "model")
    if status in (400, 422):
        cooldown = 600 if any(s in low for s in ("not enabled", "not supported", "invalid argument")) else 120
        return ProviderError("bad_request", snippet, status, cooldown, "model")
    if status == 408 or status >= 500:
        return ProviderError("server", snippet, status, retry or 30, "model")
    return ProviderError("server", snippet or f"HTTP {status}", status, 30, "model")


def _wrap_transport(exc: Exception) -> ProviderError:
    if isinstance(exc, httpx.TimeoutException):
        return ProviderError("timeout", str(exc) or "timeout", 0, 30, "model")
    return ProviderError("network", str(exc) or exc.__class__.__name__, 0, 20, "model")


def _message_text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return strip_reasoning(content or "")


def extract_openai(data: dict) -> tuple[str, int, int]:
    choices = data.get("choices") or []
    if not choices:
        return "", 0, 0
    text = _message_text(choices[0].get("message") or {})
    usage = data.get("usage") or {}
    return text, int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)


def openai_chat(base_url: str, api_key: str, payload: dict, headers: dict | None = None,
                timeout: float | None = None) -> dict:
    request_headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", **(headers or {})}
    try:
        response = get_http_client().post(f"{base_url.rstrip('/')}/chat/completions", json=payload,
                                          headers=request_headers, timeout=timeout or settings.AI_REQUEST_TIMEOUT)
    except httpx.HTTPError as exc:
        raise _wrap_transport(exc) from exc
    if response.status_code >= 400:
        raise classify_error(response.status_code, response.text, response.headers)
    try:
        data = response.json()
    except ValueError as exc:
        raise ProviderError("server", "Invalid JSON from provider", response.status_code, 20) from exc
    if isinstance(data, dict) and data.get("error") and not data.get("choices"):
        err = data["error"] if isinstance(data["error"], dict) else {"message": str(data["error"])}
        code = err.get("code")
        status = int(code) if str(code).isdigit() else 400
        raise classify_error(status, json.dumps(err, ensure_ascii=False), response.headers)
    return data


class ThinkFilter:
    """Streaming filter that hides <think>…</think> sections."""

    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self):
        self.buffer = ""
        self.inside = False

    def feed(self, chunk: str) -> str:
        self.buffer += chunk
        out = []
        while self.buffer:
            if self.inside:
                end = self.buffer.find(self.CLOSE)
                if end == -1:
                    self.buffer = self.buffer[-len(self.CLOSE):]
                    break
                self.buffer = self.buffer[end + len(self.CLOSE):]
                self.inside = False
            else:
                start = self.buffer.find(self.OPEN)
                if start == -1:
                    keep = 0
                    for size in range(len(self.OPEN) - 1, 0, -1):
                        if self.buffer.endswith(self.OPEN[:size]):
                            keep = size
                            break
                    out.append(self.buffer[: len(self.buffer) - keep])
                    self.buffer = self.buffer[len(self.buffer) - keep:]
                    break
                out.append(self.buffer[:start])
                self.buffer = self.buffer[start + len(self.OPEN):]
                self.inside = True
        return "".join(out)

    def flush(self) -> str:
        rest = "" if self.inside else self.buffer
        self.buffer = ""
        return rest


def openai_stream(base_url: str, api_key: str, payload: dict, headers: dict | None = None) -> Iterator[str]:
    """Yield text deltas. Raises ProviderError before the first delta on failure."""
    request_headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", **(headers or {})}
    think = ThinkFilter()
    try:
        with get_http_client().stream("POST", f"{base_url.rstrip('/')}/chat/completions",
                                      json={**payload, "stream": True}, headers=request_headers) as response:
            if response.status_code >= 400:
                body = response.read().decode("utf-8", errors="replace")
                raise classify_error(response.status_code, body, response.headers)
            for line in response.iter_lines():
                if not line or line.startswith(":") or not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except ValueError:
                    continue
                if chunk.get("error"):
                    err = chunk["error"] if isinstance(chunk["error"], dict) else {"message": str(chunk["error"])}
                    code = err.get("code")
                    raise classify_error(int(code) if str(code).isdigit() else 500, json.dumps(err), {})
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                delta = (choices[0].get("delta") or {}).get("content") or ""
                if delta:
                    visible = think.feed(delta)
                    if visible:
                        yield visible
            tail = think.flush()
            if tail:
                yield tail
    except httpx.HTTPError as exc:
        raise _wrap_transport(exc) from exc


def anthropic_chat(api_key: str, payload: dict, base_url: str = "https://api.anthropic.com/v1") -> tuple[str, int, int]:
    messages = payload["messages"]
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    body = {
        "model": payload["model"],
        "max_tokens": payload.get("max_tokens") or 1024,
        "messages": [m for m in messages if m["role"] in ("user", "assistant")],
        "temperature": payload.get("temperature", 0.5),
    }
    if system:
        body["system"] = system
    try:
        response = get_http_client().post(
            f"{base_url.rstrip('/')}/messages", json=body,
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        )
    except httpx.HTTPError as exc:
        raise _wrap_transport(exc) from exc
    if response.status_code >= 400:
        raise classify_error(response.status_code, response.text, response.headers)
    data = response.json()
    text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
    usage = data.get("usage") or {}
    return strip_reasoning(text), int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)
