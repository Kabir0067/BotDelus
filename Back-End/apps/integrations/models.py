import json

from django.db import models
from django.utils import timezone

from apps.common.encryption import decrypt_secret, encrypt_secret
from apps.common.models import BaseModel

EVENTS = ("lead.created", "payment.paid", "handoff.requested", "contact.created")


class Integration(BaseModel):
    class Kind(models.TextChoices):
        GOOGLE_SHEETS = "google_sheets", "Google Sheets"
        BITRIX24 = "bitrix24", "Bitrix24"
        AMOCRM = "amocrm", "amoCRM / Kommo"
        WEBHOOK = "webhook", "Webhook (Zapier, Make, n8n, any CRM)"

    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="integrations")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    name = models.CharField(max_length=120)
    config = models.JSONField(default=dict, blank=True, help_text="Non-secret settings")
    secrets_encrypted = models.TextField(blank=True)
    events = models.JSONField(default=list, blank=True)
    bot_ids = models.JSONField(default=list, blank=True, help_text="Empty = all bots of the workspace")
    is_active = models.BooleanField(default=True)
    last_status = models.CharField(max_length=10, blank=True)
    last_error = models.CharField(max_length=500, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["workspace", "is_active"])]

    def __str__(self):
        return f"{self.kind}: {self.name}"

    def set_secrets(self, data: dict):
        self.secrets_encrypted = encrypt_secret(json.dumps(data)) if data else ""

    def get_secrets(self) -> dict:
        raw = decrypt_secret(self.secrets_encrypted)
        try:
            return json.loads(raw) if raw else {}
        except ValueError:
            return {}

    def accepts(self, event: str, bot_id) -> bool:
        if not self.is_active or event not in (self.events or []):
            return False
        return not self.bot_ids or str(bot_id) in {str(b) for b in self.bot_ids}


class IntegrationDelivery(models.Model):
    class Status(models.TextChoices):
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"

    integration = models.ForeignKey(Integration, on_delete=models.CASCADE, related_name="deliveries")
    event = models.CharField(max_length=32)
    status = models.CharField(max_length=10, choices=Status.choices)
    response_code = models.PositiveSmallIntegerField(null=True, blank=True)
    error = models.CharField(max_length=500, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    attempts = models.PositiveSmallIntegerField(default=1)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["integration", "-created_at"])]
