"""Multilingual (English / Russian / Tajik) helpers used across the whole platform."""
from __future__ import annotations

from typing import Any

from django.utils import translation

SUPPORTED_LANGUAGES = ("en", "ru", "tg")
DEFAULT_LANGUAGE = "en"
LANGUAGE_CHOICES = [("en", "English"), ("ru", "Русский"), ("tg", "Тоҷикӣ")]
# Languages whose speakers usually prefer Russian over English.
RUSSIAN_FRIENDLY = {"ru", "uk", "be", "kk", "ky", "uz", "az", "hy", "ka", "tk", "mo"}


def normalize_language(value: Any, default: str = DEFAULT_LANGUAGE) -> str:
    if not value:
        return default
    code = str(value).strip().lower().replace("_", "-").split("-")[0]
    if code == "tj":
        code = "tg"
    return code if code in SUPPORTED_LANGUAGES else default


def language_from_locale(value: str | None, default: str = DEFAULT_LANGUAGE) -> str:
    """Map any locale (e.g. Telegram `language_code`) to en/ru/tg."""
    if not value:
        return default
    code = str(value).strip().lower().replace("_", "-").split("-")[0]
    if code in {"tg", "tj"}:
        return "tg"
    if code in RUSSIAN_FRIENDLY:
        return "ru"
    return "en" if code else default


def parse_accept_language(header: str | None) -> str | None:
    if not header:
        return None
    weighted = []
    for index, part in enumerate(header.split(",")):
        pieces = part.strip().split(";")
        tag = pieces[0].strip().lower()
        quality = 1.0
        for piece in pieces[1:]:
            if piece.strip().startswith("q="):
                try:
                    quality = float(piece.strip()[2:])
                except ValueError:
                    quality = 0.0
        weighted.append((-quality, index, tag))
    for _, _, tag in sorted(weighted):
        code = tag.split("-")[0]
        if code in SUPPORTED_LANGUAGES:
            return code
    return None


def get_request_language(request=None) -> str:
    """?lang= → Accept-Language → user's saved language → English."""
    if request is None:
        return normalize_language(translation.get_language())
    getter = getattr(request, "GET", None)
    explicit = getter.get("lang") if getter is not None else None
    if explicit and normalize_language(explicit, "") in SUPPORTED_LANGUAGES:
        return normalize_language(explicit)
    meta = getattr(request, "META", {}) or {}
    header_lang = parse_accept_language(meta.get("HTTP_ACCEPT_LANGUAGE"))
    if header_lang:
        return header_lang
    user = getattr(request, "_user", None) or getattr(getattr(request, "_request", None), "user", None)
    if user is not None and getattr(user, "is_authenticated", False):
        return normalize_language(getattr(user, "language", None))
    return DEFAULT_LANGUAGE


def L(en: str, ru: str, tg: str | None = None) -> dict[str, str]:
    """Build a multilingual value (English, Russian, Tajik)."""
    return {"en": en, "ru": ru, "tg": tg if tg is not None else ru}


def localized(value: Any, language: str | None = None) -> Any:
    """Pick the requested language from a {"en": ..., "ru": ..., "tg": ...} value."""
    if not isinstance(value, dict) or not ({"en", "ru", "tg"} & set(value)):
        return value
    lang = normalize_language(language)
    return value.get(lang) or value.get(DEFAULT_LANGUAGE) or value.get("ru") or value.get("tg") or ""


def tr(en: str, ru: str, language: str | None = None, tg: str | None = None) -> str:
    lang = normalize_language(language)
    if lang == "tg":
        return tg if tg is not None else ru
    return ru if lang == "ru" else en
