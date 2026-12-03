"""Model catalogue for platform AI: curated seeds + live sync + strength ranking.

Free models change constantly, so the catalogue is refreshed from the providers
(`python manage.py sync_ai_models`, Celery beat every AI_MODEL_SYNC_HOURS) and
unknown models are ranked with a heuristic based on family and parameter count.
"""
from __future__ import annotations

import logging
import re
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger("botdelus.ai")

CANDIDATES_CACHE_KEY = "ai:catalog:candidates:v2"

NON_CHAT = re.compile(
    r"(whisper|tts|orpheus|guard|safeguard|playai|embed|moderation|lyria|audio|speech|transcrib|rerank|"
    r"image-gen|dall-?e|stable-diffusion|flux|imagen|veo|sora|distil-whisper)",
    re.I,
)

# (provider, model_id, display name, strength score, speed, context window) — strongest first.
SEED_MODELS = [
    ("groq", "minimaxai/minimax-m2.7", "MiniMax M2.7", 90, 80, 196608),
    ("groq", "openai/gpt-oss-120b", "GPT-OSS 120B", 88, 88, 131072),
    ("groq", "meta-models/muse-spark-open", "Muse Spark", 85, 85, 131072),
    ("groq", "qwen/qwen3.8-27b", "Qwen 3.8 27B", 83, 88, 131072),
    ("groq", "llama-3.3-70b-versatile", "Llama 3.3 70B", 80, 88, 131072),
    ("groq", "meta-llama/llama-4-maverick-17b-128e-instruct", "Llama 4 Maverick", 79, 92, 131072),
    ("groq", "openai/gpt-oss-20b", "GPT-OSS 20B", 75, 96, 131072),
    ("groq", "meta-llama/llama-4-scout-17b-16e-instruct", "Llama 4 Scout", 72, 96, 131072),
    ("groq", "llama-3.1-8b-instant", "Llama 3.1 8B Instant", 58, 100, 131072),
    ("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free", "Nemotron 3 Ultra 550B", 90, 50, 1000000),
    ("openrouter", "google/gemma-4-31b-it:free", "Gemma 4 31B", 82, 65, 262144),
    ("openrouter", "nvidia/nemotron-3.5-super-vl:free", "Nemotron 3.5 Super", 82, 60, 1000000),
    ("openrouter", "baidu/ernie-5.5-flash-preview:free", "ERNIE 5.5 Flash", 79, 75, 1024000),
    ("openrouter", "google/gemma-4-26b-a4b-it:free", "Gemma 4 26B", 77, 75, 262144),
    ("openrouter", "inclusionai/ling-3.2-flash:free", "Ling 3.2 Flash", 76, 75, 1048576),
    ("openrouter", "nvidia/nemotron-3.5-lightning:free", "Nemotron 3.5 Lightning", 74, 85, 1000000),
    ("openrouter", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free", "Nemotron 3 Nano Omni", 68, 70, 256000),
    ("openrouter", "particle-ai/particle-1:free", "Particle 1", 66, 70, 1048576),
    ("openrouter", "recursive/flint-v1.0:free", "Flint 1.0", 62, 70, 262144),
    ("openrouter", "openrouter/free", "OpenRouter Free Router", 57, 60, 200000),
    ("openrouter", "liquid/lfm-3-1.7b:free", "LFM 3 1.7B", 42, 95, 262144),
    # Gemini "latest" aliases are stable names Google keeps pointing at the current free models (vision included)
    ("gemini", "gemini-flash-latest", "Gemini Flash (latest)", 82, 85, 1000000),
    ("gemini", "gemini-flash-lite-latest", "Gemini Flash-Lite (latest)", 75, 95, 1000000),
]
KNOWN_SCORES = {mid.lower(): (score, speed) for _, mid, _, score, speed, _ in SEED_MODELS}

# First matching family wins; scores reflect general quality incl. Russian-language ability.
FAMILY_SCORES = [
    (r"claude-(opus|sonnet)", 92), (r"gpt-5|o3\b|o4", 90), (r"kimi-k[2-9]", 88), (r"minimax-m[2-9]", 88),
    (r"deepseek-(r1|v3|v4|chat)", 87), (r"gpt-oss-120b", 87), (r"qwen3.*(235b|480b|max|coder)", 87),
    (r"nemotron.*ultra", 88), (r"glm-(4\.[5-9]|5)", 85), (r"gemini-(2\.5|3)", 86), (r"grok-[3-9]", 84),
    (r"llama-3\.1-405b", 83), (r"nemotron.*super", 81), (r"qwen3", 80), (r"gemini", 80),
    (r"llama-4-maverick", 79), (r"llama-3\.[13]-70b", 79), (r"gemma-4", 78), (r"mistral-(large|medium)", 79),
    (r"ernie", 76), (r"gpt-oss-20b", 75), (r"llama-4-scout", 72), (r"gemma-3", 71), (r"hermes", 71),
    (r"mistral-small|ministral|mistral", 69), (r"nemotron", 68), (r"phi-4", 66), (r"llama", 62), (r"gemma", 60),
]


def _param_billions(model_id: str) -> float | None:
    sizes = [float(x) for x in re.findall(r"(?<![a-z0-9.])(\d+(?:\.\d+)?)b(?![a-z])", model_id.lower())]
    return max(sizes) if sizes else None


GEMINI_SKIP = re.compile(
    r"(tts|audio|live|transcribe|translate|image|embedding|robotics|computer-use|customtools|aqa|antigravity|"
    r"deep-research|decision|genie|lyria|nano-banana|imagen|veo)",
    re.I,
)


def _gemini_score(mid: str) -> tuple[int, int]:
    """Gemini: newer version and bigger tier first (3.8 > 3.5 > 2.5, pro > flash > flash-lite)."""
    if mid.startswith("gemma"):
        return (76, 70) if "31b" in mid else (72, 80)
    aliases = {"gemini-pro-latest": (86, 55), "gemini-flash-latest": (82, 85), "gemini-flash-lite-latest": (75, 95)}
    if mid in aliases:
        return aliases[mid]
    match = re.match(r"gemini-(\d+(?:\.\d+)?)-?(pro|flash-lite|flash)?", mid)
    if not match:
        return 76, 70  # unknown / codename models: tried after the proven ones
    version = float(match.group(1))
    tier = match.group(2) or ""
    score, speed = {"pro": (85, 55), "flash": (81, 85), "flash-lite": (75, 95)}.get(tier, (78, 70))
    score += max(-4, min(3, round((version - 3) * 2)))
    if re.search(r"(preview|exp)", mid):
        score -= 3
    return max(40, min(94, score)), speed


def estimate_score(model_id: str, context: int = 0) -> tuple[int, int]:
    """Return (strength, speed) for a model id."""
    mid = model_id.lower()
    if mid in KNOWN_SCORES:
        return KNOWN_SCORES[mid]
    if mid.startswith(("gemini", "gemma")) and "/" not in mid:
        return _gemini_score(mid)
    score = None
    for pattern, value in FAMILY_SCORES:
        if re.search(pattern, mid):
            score = value
            break
    size = _param_billions(mid)
    if score is None:
        if size is None:
            score = 62
        else:
            score = 84 if size >= 300 else 80 if size >= 100 else 76 if size >= 60 else 71 if size >= 25 \
                else 64 if size >= 10 else 56 if size >= 5 else 46
    if re.search(r"(nano|tiny|mini\b|-mini|lite|small|instant|lightning|flash)", mid):
        score -= 3
    if re.search(r"(preview|exp\b|-exp|beta)", mid):
        score -= 1
    if context and context >= 128000:
        score += 1
    speed = 60
    if re.search(r"(flash|instant|lightning|lite|mini|nano)", mid):
        speed += 20
    if size and size >= 300:
        speed -= 15
    return max(30, min(95, score)), max(10, min(100, speed))


def seed_models(force: bool = False) -> int:
    from .models import AIModel

    created = 0
    for provider, model_id, name, score, speed, context in SEED_MODELS:
        obj, was_created = AIModel.objects.get_or_create(
            provider=provider, model_id=model_id,
            defaults={"display_name": name, "score": score, "speed": speed, "context_window": context,
                      "source": "seed", "supports_vision": provider == "gemini"},
        )
        created += int(was_created)
        if force and not was_created and not obj.score_locked:
            AIModel.objects.filter(pk=obj.pk).update(score=score, speed=speed, display_name=name)
    invalidate_candidates()
    return created


def invalidate_candidates():
    cache.delete(CANDIDATES_CACHE_KEY)


def _upsert(provider: str, model_id: str, *, name: str, context: int, supports_vision: bool, meta: dict) -> str:
    from .models import AIModel

    score, speed = estimate_score(model_id, context)
    if provider == "groq":
        speed = max(speed, 85)
    now = timezone.now()
    obj = AIModel.objects.filter(provider=provider, model_id=model_id).first()
    if obj is None:
        AIModel.objects.create(
            provider=provider, model_id=model_id, display_name=name[:200], context_window=context or 32768,
            score=score, speed=speed, supports_vision=supports_vision, source="sync", last_synced_at=now, meta=meta,
        )
        return "added"
    retired = (not obj.is_available and (obj.last_error or "").startswith("not_found")
               and obj.last_failure_at and now - obj.last_failure_at < timedelta(days=7))
    fields = {"is_available": not retired, "last_synced_at": now, "context_window": context or obj.context_window,
              "supports_vision": supports_vision, "meta": meta}
    if name:
        fields["display_name"] = name[:200]
    if not obj.score_locked and obj.source != "seed":
        fields.update(score=score, speed=speed)
    AIModel.objects.filter(pk=obj.pk).update(**fields)
    return "updated"


def _mark_missing(provider: str, seen: set[str]) -> int:
    from .models import AIModel

    return AIModel.objects.filter(provider=provider, is_available=True).exclude(model_id__in=seen).update(
        is_available=False, last_error="Not listed by provider during sync"
    )


def sync_groq() -> dict:
    from .clients import get_http_client

    keys = settings.GROQ_API_KEYS
    if not keys:
        return {"skipped": "GROQ_API_KEYS not set"}
    last_error = ""
    for key in keys:
        try:
            response = get_http_client().get(f"{settings.GROQ_BASE_URL}/models",
                                             headers={"Authorization": f"Bearer {key}"}, timeout=20)
        except Exception as exc:  # pragma: no cover - network
            last_error = str(exc)
            continue
        if response.status_code != 200:
            last_error = f"HTTP {response.status_code}"
            continue
        stats, seen = {"added": 0, "updated": 0}, set()
        for item in response.json().get("data", []):
            model_id = item.get("id", "")
            if not model_id or NON_CHAT.search(model_id) or item.get("active") is False:
                continue
            seen.add(model_id)
            result = _upsert("groq", model_id, name=model_id, context=int(item.get("context_window") or 0),
                             supports_vision="vision" in model_id or "maverick" in model_id or "scout" in model_id,
                             meta={"owned_by": item.get("owned_by"),
                                   "max_completion_tokens": item.get("max_completion_tokens")})
            stats[result] += 1
        if seen:
            stats["disabled"] = _mark_missing("groq", seen)
        return stats
    return {"error": last_error}


def _is_zero_price(value) -> bool:
    if value in (None, "", 0, 0.0):
        return True
    try:
        return float(value) == 0.0
    except (TypeError, ValueError):
        return False


def _is_free_openrouter(item: dict) -> bool:
    pricing = item.get("pricing") or {}
    zero = all(_is_zero_price(pricing.get(k)) for k in ("prompt", "completion", "request"))
    return item.get("id", "").endswith(":free") or (bool(pricing) and zero)


def sync_openrouter() -> dict:
    from .clients import get_http_client

    try:
        response = get_http_client().get(f"{settings.OPENROUTER_BASE_URL}/models", timeout=30)
    except Exception as exc:  # pragma: no cover - network
        return {"error": str(exc)}
    if response.status_code != 200:
        return {"error": f"HTTP {response.status_code}"}
    stats, seen = {"added": 0, "updated": 0}, set()
    for item in response.json().get("data", []):
        model_id = item.get("id", "")
        arch = item.get("architecture") or {}
        outputs = arch.get("output_modalities") or ["text"]
        inputs = arch.get("input_modalities") or ["text"]
        if not model_id or not _is_free_openrouter(item) or NON_CHAT.search(model_id):
            continue
        if "text" not in outputs or "text" not in inputs:
            continue
        seen.add(model_id)
        result = _upsert("openrouter", model_id, name=item.get("name") or model_id,
                         context=int(item.get("context_length") or 0), supports_vision="image" in inputs,
                         meta={"created": item.get("created")})
        stats[result] += 1
    if seen:
        stats["disabled"] = _mark_missing("openrouter", seen)
    return stats


def sync_gemini() -> dict:
    from .clients import get_http_client

    keys = settings.GEMINI_API_KEYS
    if not keys:
        return {"skipped": "GEMINI_API_KEY not set"}
    last_error = ""
    for key in keys:
        try:
            response = get_http_client().get(f"{settings.GEMINI_BASE_URL}/models",
                                             headers={"Authorization": f"Bearer {key}"}, timeout=20)
        except Exception as exc:  # pragma: no cover - network
            last_error = str(exc)
            continue
        if response.status_code != 200:
            last_error = f"HTTP {response.status_code}"
            continue
        stats, seen = {"added": 0, "updated": 0}, set()
        for item in response.json().get("data", []):
            model_id = str(item.get("id", "")).removeprefix("models/")
            if not model_id.startswith(("gemini", "gemma")) or GEMINI_SKIP.search(model_id):
                continue
            seen.add(model_id)
            result = _upsert("gemini", model_id, name=model_id, context=1_000_000 if model_id.startswith("gemini") else 128000,
                             supports_vision=True, meta={"owned_by": item.get("owned_by")})
            stats[result] += 1
        if seen:
            stats["disabled"] = _mark_missing("gemini", seen)
        return stats
    return {"error": last_error}


def sync_all() -> dict:
    seed_models()
    result = {"groq": sync_groq(), "openrouter": sync_openrouter(), "gemini": sync_gemini()}
    invalidate_candidates()
    logger.info("AI catalogue synced: %s", result)
    return result
