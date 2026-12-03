"""Minimal, robust Telegram Bot API client."""
from __future__ import annotations

import logging
import re

import httpx
from django.conf import settings

logger = logging.getLogger("botdelus.telegram")
TOKEN_RE = re.compile(r"^\d{5,15}:[A-Za-z0-9_-]{30,64}$")


class TelegramError(Exception):
    def __init__(self, description: str, status: int = 0, error_code: int = 0, retry_after: int | None = None):
        super().__init__(description)
        self.description = description
        self.status = status
        self.error_code = error_code
        self.retry_after = retry_after

    @property
    def blocked(self) -> bool:
        low = self.description.lower()
        return self.error_code == 403 or "blocked" in low or "deactivated" in low or "chat not found" in low


_client: httpx.Client | None = None


def _http() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(timeout=httpx.Timeout(20, connect=8),
                               limits=httpx.Limits(max_connections=100, max_keepalive_connections=20))
    return _client


def valid_token_format(token: str) -> bool:
    return bool(TOKEN_RE.match((token or "").strip()))


class TelegramClient:
    def __init__(self, token: str):
        self.token = token.strip()

    def call(self, method: str, payload: dict | None = None, timeout: float = 20) -> dict | list | bool:
        url = f"{settings.TELEGRAM_API_BASE}/bot{self.token}/{method}"
        try:
            response = _http().post(url, json=payload or {}, timeout=timeout)
        except httpx.HTTPError as exc:
            raise TelegramError(f"Network error: {exc}") from exc
        try:
            data = response.json()
        except ValueError as exc:
            raise TelegramError(f"Invalid response ({response.status_code})", response.status_code) from exc
        if not data.get("ok"):
            params = data.get("parameters") or {}
            raise TelegramError(data.get("description", "Telegram error"), response.status_code,
                                int(data.get("error_code") or response.status_code), params.get("retry_after"))
        return data.get("result")

    # convenience wrappers -----------------------------------------------------------
    def get_me(self) -> dict:
        return self.call("getMe")

    def set_webhook(self, url: str, secret: str) -> bool:
        return self.call("setWebhook", {
            "url": url, "secret_token": secret, "max_connections": 40, "drop_pending_updates": False,
            "allowed_updates": ["message", "edited_message", "callback_query", "my_chat_member", "pre_checkout_query"],
        })

    def get_updates(self, offset: int = 0, timeout: int = 25) -> list[dict]:
        return self.call(
            "getUpdates",
            {
                "offset": offset,
                "timeout": timeout,
                "allowed_updates": ["message", "edited_message", "callback_query", "my_chat_member", "pre_checkout_query"],
            },
            timeout=timeout + 15,
        ) or []

    def delete_webhook(self) -> bool:
        return self.call("deleteWebhook", {"drop_pending_updates": False})

    def webhook_info(self) -> dict:
        return self.call("getWebhookInfo")

    def set_commands(self, commands: list[dict]) -> bool:
        return self.call("setMyCommands", {"commands": commands})

    def send_chat_action(self, chat_id, action: str = "typing"):
        try:
            self.call("sendChatAction", {"chat_id": chat_id, "action": action}, timeout=5)
        except TelegramError:
            pass

    def download_file(self, file_id: str, max_bytes: int = 20 * 1024 * 1024) -> tuple[bytes, str]:
        """Download a user file (photo, voice…) → (content, file_path)."""
        info = self.call("getFile", {"file_id": file_id})
        path = info.get("file_path", "")
        if not path or int(info.get("file_size") or 0) > max_bytes:
            raise TelegramError("File is too large or unavailable")
        try:
            response = _http().get(f"{settings.TELEGRAM_API_BASE}/file/bot{self.token}/{path}", timeout=60)
        except httpx.HTTPError as exc:
            raise TelegramError(f"Network error: {exc}") from exc
        if response.status_code != 200:
            raise TelegramError(f"Download failed ({response.status_code})", response.status_code)
        return response.content[:max_bytes], path

    def answer_callback(self, callback_id: str, text: str = ""):
        try:
            self.call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text[:190]}, timeout=5)
        except TelegramError:
            pass
