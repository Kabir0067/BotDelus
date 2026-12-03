from django.db import models
from django.utils import timezone

from apps.common.models import BaseModel


class Plan(BaseModel):
    code = models.SlugField(max_length=32, unique=True)
    name = models.JSONField(default=dict)
    description = models.JSONField(default=dict, blank=True)
    price_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default="USD")
    max_bots = models.PositiveIntegerField(default=3)
    max_messages_month = models.PositiveIntegerField(default=2000)
    max_ai_requests_month = models.PositiveIntegerField(default=300)
    max_knowledge_sources = models.PositiveIntegerField(default=10, help_text="Per bot")
    max_members = models.PositiveIntegerField(default=2)
    features = models.JSONField(default=list, blank=True)
    is_public = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "price_monthly"]

    def __str__(self):
        return self.code

    def has_feature(self, feature: str) -> bool:
        return feature in (self.features or [])


class Subscription(BaseModel):
    class Status(models.TextChoices):
        TRIALING = "trialing", "Trial"
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past due"
        CANCELED = "canceled", "Canceled"

    workspace = models.OneToOneField("workspaces.Workspace", on_delete=models.CASCADE, related_name="subscription")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    trial_ends_at = models.DateTimeField(null=True, blank=True)
    current_period_start = models.DateTimeField(default=timezone.now)
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.workspace_id} · {self.plan_id} ({self.status})"


class UsageCounter(models.Model):
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="usage_counters")
    period = models.CharField(max_length=7, help_text="YYYY-MM")
    metric = models.CharField(max_length=32)
    value = models.PositiveBigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "period", "metric"], name="uniq_usage_counter")]

    def __str__(self):
        return f"{self.workspace_id} {self.period} {self.metric}={self.value}"


def receipt_path(instance, filename):
    import os
    import uuid

    ext = os.path.splitext(filename)[1].lower()[:8]
    return f"receipts/{instance.workspace_id}/{uuid.uuid4().hex}{ext}"


class Invoice(BaseModel):
    """Payment for a BotDelus plan (bank transfer with receipt, or Stripe card checkout)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for payment"
        UNDER_REVIEW = "under_review", "Receipt under review"
        PAID = "paid", "Paid"
        REJECTED = "rejected", "Rejected"
        CANCELED = "canceled", "Canceled"

    class Provider(models.TextChoices):
        MANUAL = "manual", "Bank transfer / card-to-card"
        STRIPE = "stripe", "Stripe (card)"
        WALLET = "wallet", "BotDelus balance"

    number = models.CharField(max_length=20, unique=True)
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="invoices")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="invoices")
    months = models.PositiveSmallIntegerField(default=1)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="USD")
    provider = models.CharField(max_length=10, choices=Provider.choices, default=Provider.MANUAL)
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.PENDING, db_index=True)
    provider_ref = models.CharField(max_length=255, blank=True)
    checkout_url = models.URLField(max_length=1000, blank=True)
    receipt = models.FileField(upload_to=receipt_path, blank=True)
    receipt_uploaded_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=500, blank=True)
    reviewed_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["workspace", "-created_at"])]

    def __str__(self):
        return f"{self.number} · {self.amount} {self.currency} ({self.status})"
