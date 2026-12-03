from __future__ import annotations

import hmac

from django.utils import timezone
from rest_framework import authentication, exceptions

from apps.common.encryption import sha256_hex


class APIKeyAuthentication(authentication.BaseAuthentication):
    """`X-API-Key: bg_<prefix>_<secret>` — acts as the key creator inside the key's workspace."""

    header = "HTTP_X_API_KEY"

    def authenticate(self, request):
        raw = request.META.get(self.header, "").strip()
        if not raw:
            return None
        parts = raw.split("_", 2)
        if len(parts) != 3 or parts[0] != "bg":
            raise exceptions.AuthenticationFailed("Invalid API key.")
        from .models import APIKey

        key = APIKey.objects.select_related("workspace", "created_by").filter(prefix=parts[1]).first()
        if key is None or not hmac.compare_digest(key.key_hash, sha256_hex(raw)):
            raise exceptions.AuthenticationFailed("Invalid API key.")
        if not key.is_active or not key.workspace.is_active or key.workspace.deleted_at:
            raise exceptions.AuthenticationFailed("API key is revoked or expired.")
        if not key.created_by.is_active:
            raise exceptions.AuthenticationFailed("Invalid API key.")
        now = timezone.now()
        if key.last_used_at is None or (now - key.last_used_at).total_seconds() > 60:
            APIKey.objects.filter(pk=key.pk).update(last_used_at=now)
        return key.created_by, key

    def authenticate_header(self, request):
        return "X-API-Key"
