"""Django e-mail backend that sends through the Gmail API (OAuth2 refresh token).

Use when SMTP is blocked by your host. Get a refresh token with:
    python manage.py gmail_oauth
"""
from __future__ import annotations

import base64
import logging

import httpx
from django.conf import settings
from django.core.cache import cache
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger("botdelus.email")

TOKEN_URL = "https://oauth2.googleapis.com/token"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
CACHE_KEY = "gmail_api:access_token"


def gmail_access_token() -> str:
    token = cache.get(CACHE_KEY)
    if token:
        return token
    response = httpx.post(
        TOKEN_URL,
        data={
            "client_id": settings.GMAIL_API_CLIENT_ID,
            "client_secret": settings.GMAIL_API_CLIENT_SECRET,
            "refresh_token": settings.GMAIL_API_REFRESH_TOKEN,
            "grant_type": "refresh_token",
        },
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    token = payload["access_token"]
    cache.set(CACHE_KEY, token, max(60, int(payload.get("expires_in", 3600)) - 120))
    return token


class GmailAPIEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        sent = 0
        try:
            token = gmail_access_token()
        except Exception:
            logger.exception("Gmail API: cannot obtain access token")
            if not self.fail_silently:
                raise
            return 0
        with httpx.Client(timeout=30) as client:
            for message in email_messages:
                raw = base64.urlsafe_b64encode(message.message().as_bytes()).decode("ascii")
                response = client.post(SEND_URL, json={"raw": raw}, headers={"Authorization": f"Bearer {token}"})
                if response.status_code in (200, 202):
                    sent += 1
                    continue
                logger.error("Gmail API send failed: %s %s", response.status_code, response.text[:300])
                if response.status_code == 401:
                    cache.delete(CACHE_KEY)
                if not self.fail_silently:
                    raise RuntimeError(f"Gmail API error {response.status_code}")
        return sent
