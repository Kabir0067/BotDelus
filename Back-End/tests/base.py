from __future__ import annotations

import json
import re

import httpx
from django.core import mail
from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.accounts.tokens import tokens_for_user
from apps.ai.clients import set_http_client

PASSWORD = "Str0ng-Passw0rd!"


def chat_response(text: str, status: int = 200, headers: dict | None = None) -> httpx.Response:
    if status != 200:
        return httpx.Response(status, json={"error": {"message": text}}, headers=headers or {})
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": text}}],
                                     "usage": {"prompt_tokens": 12, "completion_tokens": 7}})


class AIMock:
    """httpx MockTransport that answers chat completions via a user function and records calls."""

    def __init__(self, responder):
        self.responder = responder
        self.calls: list[dict] = []
        self.client = httpx.Client(transport=httpx.MockTransport(self._handle))

    def _handle(self, request: httpx.Request) -> httpx.Response:
        try:
            body = json.loads(request.content or b"{}") if request.method == "POST" else {}
        except ValueError:  # form-encoded (Stripe) or multipart (Whisper) bodies
            body = {"_raw": request.content[:2000]}
        model = body.get("model") if isinstance(body, dict) else None
        call = {"url": str(request.url), "model": model, "auth": request.headers.get("authorization", ""),
                "body": body}
        self.calls.append(call)
        return self.responder(call)

    @property
    def models(self) -> list[str]:
        return [c["model"] for c in self.calls]


class BaseAPITest(APITestCase):
    def setUp(self):
        cache.clear()
        set_http_client(None)

    def tearDown(self):
        set_http_client(None)

    def mock_ai(self, responder) -> AIMock:
        mock = AIMock(responder)
        set_http_client(mock.client)
        return mock

    def make_user(self, email="owner@example.com", password=PASSWORD, verified=True, **extra) -> User:
        return User.objects.create_user(email=email, password=password, email_verified=verified,
                                        first_name=extra.pop("first_name", "Alex"), **extra)

    def login_as(self, user) -> dict:
        tokens = tokens_for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        return tokens

    @staticmethod
    def last_code() -> str:
        body = mail.outbox[-1].body
        return re.search(r":\s*(\d{6})", body).group(1)
