"""Google Sign-In: ID-token (GIS button), authorization-code and access-token flows.

All flows end with a Google-verified profile; the browser is never trusted blindly.
"""
from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
from django.conf import settings
from django.core import signing

from apps.common.exceptions import AppError

logger = logging.getLogger("botdelus.google")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
STATE_SALT = "botdelus.google-state"


@dataclass
class GoogleProfile:
    sub: str
    email: str
    email_verified: bool
    given_name: str = ""
    family_name: str = ""
    picture: str = ""
    locale: str = ""


def is_configured() -> bool:
    return bool(settings.GOOGLE_CLIENT_IDS)


def _require_config(need_secret: bool = False):
    if not is_configured() or (need_secret and not settings.GOOGLE_CLIENT_SECRET):
        raise AppError("google.not_configured", 503)


def _profile(info: dict) -> GoogleProfile:
    verified = info.get("email_verified")
    verified = verified is True or str(verified).lower() == "true"
    if not info.get("sub") or not info.get("email"):
        raise AppError("google.no_email")
    if not verified:
        raise AppError("google.email_not_verified")
    return GoogleProfile(
        sub=str(info["sub"]),
        email=str(info["email"]).lower(),
        email_verified=True,
        given_name=(info.get("given_name") or "")[:150],
        family_name=(info.get("family_name") or "")[:150],
        picture=(info.get("picture") or "")[:600],
        locale=info.get("locale") or "",
    )


def verify_id_token(credential: str) -> GoogleProfile:
    _require_config()
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    try:
        info = id_token.verify_oauth2_token(
            credential, google_requests.Request(), audience=settings.GOOGLE_CLIENT_IDS, clock_skew_in_seconds=10
        )
    except ValueError as exc:
        logger.info("Rejected Google ID token: %s", exc)
        raise AppError("google.invalid_token", 401) from exc
    return _profile(info)


def exchange_code(code: str, redirect_uri: str | None = None) -> GoogleProfile:
    _require_config(need_secret=True)
    try:
        response = httpx.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": redirect_uri or settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            timeout=15,
        )
    except httpx.HTTPError as exc:
        raise AppError("google.unavailable", 503) from exc
    if response.status_code != 200:
        logger.info("Google code exchange failed: %s", response.text[:300])
        raise AppError("google.invalid_code", 401)
    id_tok = response.json().get("id_token")
    if not id_tok:
        raise AppError("google.invalid_code", 401)
    return verify_id_token(id_tok)


def verify_access_token(access_token: str) -> GoogleProfile:
    _require_config()
    try:
        info = httpx.get(TOKENINFO_URL, params={"access_token": access_token}, timeout=15)
        if info.status_code != 200:
            raise AppError("google.invalid_token", 401)
        data = info.json()
        audience = data.get("aud") or data.get("azp")
        if audience not in settings.GOOGLE_CLIENT_IDS:
            raise AppError("google.invalid_token", 401)
        profile = httpx.get(USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}, timeout=15)
    except httpx.HTTPError as exc:
        raise AppError("google.unavailable", 503) from exc
    if profile.status_code != 200:
        raise AppError("google.invalid_token", 401)
    return _profile(profile.json())


def make_state() -> str:
    return signing.dumps({"n": secrets.token_urlsafe(12)}, salt=STATE_SALT)


def check_state(state: str) -> bool:
    try:
        signing.loads(state, salt=STATE_SALT, max_age=900)
        return True
    except signing.BadSignature:
        return False


def authorization_url(redirect_uri: str | None = None, language: str = "en") -> dict:
    _require_config(need_secret=True)
    state = make_state()
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": redirect_uri or settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "online",
        "include_granted_scopes": "true",
        "prompt": "select_account",
        "state": state,
        "hl": language,
    }
    return {"url": f"{AUTH_URL}?{urlencode(params)}", "state": state, "redirect_uri": params["redirect_uri"]}
