"""Bring-your-own-key AI providers (customer credentials)."""
from __future__ import annotations

import time

import httpx

from apps.common.exceptions import AppError

from .catalog import NON_CHAT
from .clients import ProviderError, anthropic_chat, extract_openai, get_http_client, openai_chat
from .router import AIResult

PROVIDER_PRESETS = {
    "openai": {"name": "OpenAI", "style": "openai", "base_url": "https://api.openai.com/v1",
               "keys_url": "https://platform.openai.com/api-keys"},
    "anthropic": {"name": "Anthropic Claude", "style": "anthropic", "base_url": "https://api.anthropic.com/v1",
                  "keys_url": "https://console.anthropic.com/settings/keys",
                  "suggested_models": ["claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"]},
    "google": {"name": "Google Gemini", "style": "openai",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
               "keys_url": "https://aistudio.google.com/apikey"},
    "deepseek": {"name": "DeepSeek", "style": "openai", "base_url": "https://api.deepseek.com/v1",
                 "keys_url": "https://platform.deepseek.com/api_keys",
                 "suggested_models": ["deepseek-chat", "deepseek-reasoner"]},
    "mistral": {"name": "Mistral AI", "style": "openai", "base_url": "https://api.mistral.ai/v1",
                "keys_url": "https://console.mistral.ai/api-keys"},
    "xai": {"name": "xAI Grok", "style": "openai", "base_url": "https://api.x.ai/v1",
            "keys_url": "https://console.x.ai"},
    "groq": {"name": "Groq", "style": "openai", "base_url": "https://api.groq.com/openai/v1",
             "keys_url": "https://console.groq.com/keys"},
    "openrouter": {"name": "OpenRouter", "style": "openai", "base_url": "https://openrouter.ai/api/v1",
                   "keys_url": "https://openrouter.ai/keys"},
    "together": {"name": "Together AI", "style": "openai", "base_url": "https://api.together.xyz/v1",
                 "keys_url": "https://api.together.ai/settings/api-keys"},
    "cerebras": {"name": "Cerebras", "style": "openai", "base_url": "https://api.cerebras.ai/v1",
                 "keys_url": "https://cloud.cerebras.ai"},
    "fireworks": {"name": "Fireworks AI", "style": "openai", "base_url": "https://api.fireworks.ai/inference/v1",
                  "keys_url": "https://fireworks.ai/account/api-keys"},
    "perplexity": {"name": "Perplexity", "style": "openai", "base_url": "https://api.perplexity.ai",
                   "keys_url": "https://www.perplexity.ai/settings/api"},
    "custom": {"name": "Custom (OpenAI-compatible)", "style": "openai", "base_url": "", "keys_url": ""},
}
PROVIDER_CHOICES = [(code, meta["name"]) for code, meta in PROVIDER_PRESETS.items()]


def base_url_for(credential) -> str:
    return (credential.base_url or PROVIDER_PRESETS.get(credential.provider, {}).get("base_url") or "").rstrip("/")


def complete_with_credential(credential, messages: list[dict], *, model: str = "", max_tokens: int = 1024,
                             temperature: float = 0.5) -> AIResult:
    model = model or credential.default_model
    if not model:
        raise AppError("ai.model_required", field="model")
    api_key = credential.get_api_key()
    if not api_key:
        raise AppError("ai.credential_unreadable")
    style = PROVIDER_PRESETS.get(credential.provider, {}).get("style", "openai")
    started = time.monotonic()
    payload = {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
    if style == "anthropic":
        text, prompt_tokens, completion_tokens = anthropic_chat(api_key, payload, base_url_for(credential))
    else:
        text, prompt_tokens, completion_tokens = extract_openai(openai_chat(base_url_for(credential), api_key, payload))
    if not text.strip():
        raise ProviderError("empty", "Empty completion", 200)
    return AIResult(text=text.strip(), provider=credential.provider, model=model, prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens, latency_ms=int((time.monotonic() - started) * 1000))


def list_models(credential) -> list[str]:
    api_key = credential.get_api_key()
    style = PROVIDER_PRESETS.get(credential.provider, {}).get("style", "openai")
    headers = ({"x-api-key": api_key, "anthropic-version": "2023-06-01"} if style == "anthropic"
               else {"Authorization": f"Bearer {api_key}"})
    try:
        response = get_http_client().get(f"{base_url_for(credential)}/models", headers=headers, timeout=20)
    except httpx.HTTPError as exc:
        raise AppError("ai.provider_unreachable", 502) from exc
    if response.status_code >= 400:
        raise AppError("ai.credential_invalid", 400, detail=response.text[:200])
    try:
        items = response.json().get("data") or response.json().get("models") or []
    except ValueError as exc:
        raise AppError("ai.provider_unreachable", 502) from exc
    ids = []
    for item in items:
        model_id = (item.get("id") or item.get("name") or "").replace("models/", "")
        if model_id and not NON_CHAT.search(model_id):
            ids.append(model_id)
    suggested = PROVIDER_PRESETS.get(credential.provider, {}).get("suggested_models", [])
    return sorted(set(ids)) or suggested


def test_credential(credential, model: str = "") -> dict:
    from django.utils import timezone

    ok, error, latency, used_model = False, "", 0, model or credential.default_model
    try:
        result = complete_with_credential(
            credential, [{"role": "user", "content": "Reply with the single word: OK"}], model=used_model, max_tokens=20,
            temperature=0,
        )
        ok, latency, used_model = True, result.latency_ms, result.model
    except ProviderError as exc:
        error = f"{exc.kind}: {exc.message}"
    except AppError as exc:
        error = exc.key
    credential.last_tested_at = timezone.now()
    credential.last_test_ok = ok
    credential.last_error = error[:500]
    credential.save(update_fields=["last_tested_at", "last_test_ok", "last_error", "updated_at"])
    return {"ok": ok, "error": error, "latency_ms": latency, "model": used_model}
