"""Symmetric encryption for secrets at rest (Telegram tokens, customer AI keys).

`FIELD_ENCRYPTION_KEY` accepts one or more comma-separated Fernet keys; the first
encrypts, all decrypt (zero-downtime key rotation).
"""
from __future__ import annotations

import base64
import hashlib
import logging
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings

logger = logging.getLogger("botdelus.security")


def _normalise(raw: str) -> bytes:
    raw = (raw or "").strip()
    if raw:
        try:
            Fernet(raw.encode("ascii"))
            return raw.encode("ascii")
        except Exception:  # not a Fernet key: derive one deterministically
            pass
    seed = raw or settings.SECRET_KEY
    return base64.urlsafe_b64encode(hashlib.sha256(seed.encode("utf-8")).digest())


@lru_cache(maxsize=4)
def _fernet(configured: str) -> MultiFernet:
    keys = [part for part in configured.split(",") if part.strip()] or [""]
    return MultiFernet([Fernet(_normalise(key)) for key in keys])


def encrypt_secret(value: str) -> str:
    if not value:
        return ""
    return _fernet(settings.FIELD_ENCRYPTION_KEY or "").encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str) -> str:
    if not value:
        return ""
    try:
        return _fernet(settings.FIELD_ENCRYPTION_KEY or "").decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        logger.error("Unable to decrypt a stored secret: FIELD_ENCRYPTION_KEY may have changed")
        return ""


def mask_secret(value: str, visible: int = 4) -> str:
    if not value:
        return ""
    if len(value) <= visible + 2:
        return "•" * len(value)
    return f"{value[:3]}{'•' * 8}{value[-visible:]}"


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
