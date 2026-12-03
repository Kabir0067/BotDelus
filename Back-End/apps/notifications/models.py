from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import BaseModel


class EmailLog(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    to_email = models.EmailField()
    subject = models.CharField(max_length=255)
    template = models.CharField(max_length=60)
    purpose = models.CharField(max_length=40, blank=True)
    language = models.CharField(max_length=2, default="en")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED, db_index=True)
    provider = models.CharField(max_length=20, blank=True)
    error = models.TextField(blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="email_logs")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["to_email", "-created_at"])]

    def __str__(self):
        return f"{self.template} → {self.to_email} ({self.status})"


class Notification(BaseModel):
    class Kind(models.TextChoices):
        INFO = "info", "Info"
        LEAD = "lead", "New lead"
        HANDOFF = "handoff", "Human handoff"
        BROADCAST = "broadcast", "Broadcast"
        BILLING = "billing", "Billing"
        SECURITY = "security", "Security"
        SYSTEM = "system", "System"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, null=True, blank=True,
                                  related_name="notifications")
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.INFO)
    title = models.JSONField(default=dict, help_text='{"en": "...", "ru": "..."}')
    body = models.JSONField(default=dict, blank=True)
    data = models.JSONField(default=dict, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "read_at", "-created_at"])]

    def __str__(self):
        return f"{self.kind} → {self.user_id}"
