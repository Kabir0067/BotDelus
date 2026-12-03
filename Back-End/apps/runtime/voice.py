"""Speech-to-text for voice messages (Groq Whisper — free tier), so bots understand voice like text."""
from __future__ import annotations

import logging

import httpx
from django.conf import settings

logger = logging.getLogger("botdelus.runtime")


def transcribe(audio: bytes, filename: str = "voice.ogg", language: str | None = None) -> str:
    if not audio or not settings.GROQ_API_KEYS:
        return ""
    from apps.ai.clients import get_http_client

    data = {"model": settings.VOICE_TRANSCRIBE_MODEL, "response_format": "json"}
    if language in ("ru", "en"):
        data["language"] = language
    for key in settings.GROQ_API_KEYS:
        try:
            response = get_http_client().post(
                f"{settings.GROQ_BASE_URL}/audio/transcriptions", headers={"Authorization": f"Bearer {key}"},
                data=data, files={"file": (filename, audio)}, timeout=90,
            )
        except httpx.HTTPError as exc:
            logger.info("Transcription network error: %s", exc)
            continue
        if response.status_code == 200:
            try:
                return (response.json().get("text") or "").strip()[:4000]
            except ValueError:
                return ""
        if response.status_code in (401, 403, 429, 500, 502, 503):
            continue
        logger.info("Transcription rejected: %s %s", response.status_code, response.text[:200])
        break
    return ""
