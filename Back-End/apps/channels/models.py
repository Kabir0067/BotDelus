import secrets

from django.db import models

from apps.common.encryption import decrypt_secret, encrypt_secret, mask_secret
from apps.common.models import BaseModel


def _verify_token() -> str:
    return secrets.token_urlsafe(24)


class ChannelConnection(BaseModel):
    """WhatsApp Cloud API / Instagram Messaging connection of a bot (Meta platform)."""

    class Kind(models.TextChoices):
        WHATSAPP = "whatsapp", "WhatsApp"
        INSTAGRAM = "instagram", "Instagram"

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="channel_connections")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    external_id = models.CharField(max_length=64, help_text="WhatsApp phone_number_id / Instagram account id")
    display_name = models.CharField(max_length=120, blank=True)
    access_token_encrypted = models.TextField()
    app_secret_encrypted = models.TextField(blank=True)
    verify_token = models.CharField(max_length=64, default=_verify_token)
    is_active = models.BooleanField(default=True)
    last_error = models.CharField(max_length=500, blank=True)
    last_event_at = models.DateTimeField(null=True, blank=True)
    settings = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["kind", "external_id"], condition=models.Q(is_active=True),
                                               name="uniq_active_channel")]

    def __str__(self):
        return f"{self.kind}:{self.display_name or self.external_id}"

    def set_access_token(self, value: str):
        self.access_token_encrypted = encrypt_secret(value.strip())

    def get_access_token(self) -> str:
        return decrypt_secret(self.access_token_encrypted)

    def set_app_secret(self, value: str):
        self.app_secret_encrypted = encrypt_secret(value.strip()) if value else ""

    def get_app_secret(self) -> str:
        return decrypt_secret(self.app_secret_encrypted)

    @property
    def masked_token(self) -> str:
        return mask_secret(self.get_access_token())
