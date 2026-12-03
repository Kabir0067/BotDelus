from __future__ import annotations

from django.core import signing
from django.conf import settings
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken

RESET_SALT = "botdelus.password-reset"


def tokens_for_user(user) -> dict:
    refresh = RefreshToken.for_user(user)
    refresh["ver"] = user.token_version
    refresh["email"] = user.email
    access = refresh.access_token
    return {
        "access": str(access),
        "refresh": str(refresh),
        "token_type": "Bearer",
        "access_expires_in": int(api_settings.ACCESS_TOKEN_LIFETIME.total_seconds()),
        "refresh_expires_in": int(api_settings.REFRESH_TOKEN_LIFETIME.total_seconds()),
    }


def make_reset_token(user) -> str:
    return signing.dumps({"uid": str(user.pk), "ver": user.token_version}, salt=RESET_SALT, compress=True)


def read_reset_token(token: str) -> dict | None:
    try:
        return signing.loads(token, salt=RESET_SALT, max_age=settings.PASSWORD_RESET_TOKEN_MINUTES * 60)
    except signing.BadSignature:
        return None
