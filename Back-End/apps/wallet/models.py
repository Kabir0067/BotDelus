"""Personal wallet: real-money balance (TJS), internal coins, referrals and receipt-based top-ups."""
from __future__ import annotations

import secrets
import string

from django.conf import settings
from django.db import models

from apps.common.models import BaseModel

CODE_ALPHABET = string.ascii_uppercase + string.digits


def new_referral_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


class Wallet(BaseModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet")
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Real money, in WALLET_CURRENCY")
    coins = models.BigIntegerField(default=0, help_text="Internal BotDelus coins (referral rewards, bonuses)")
    referral_code = models.CharField(max_length=16, unique=True, default=new_referral_code)
    referred_by = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="invitees")
    referral_rewarded = models.BooleanField(default=False, help_text="The inviter already got coins for this user")

    def __str__(self):
        return f"{self.user} · {self.balance} {settings.WALLET_CURRENCY} · {self.coins} coins"


class WalletTransaction(BaseModel):
    class Kind(models.TextChoices):
        TOPUP = "topup", "Top-up"
        REFERRAL = "referral", "Referral reward"
        WELCOME = "welcome", "Welcome bonus"
        CONVERT = "convert", "Coins → money"
        PURCHASE = "purchase", "Purchase"
        REFUND = "refund", "Refund"
        ADJUSTMENT = "adjustment", "Manual adjustment"

    class Unit(models.TextChoices):
        MONEY = "money", "Money"
        COINS = "coins", "Coins"

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="transactions")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    unit = models.CharField(max_length=6, choices=Unit.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2, help_text="Positive = credit, negative = debit")
    balance_after = models.DecimalField(max_digits=14, decimal_places=2)
    description = models.CharField(max_length=255, blank=True)
    meta = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["wallet", "-created_at"])]


class TopUpRequest(BaseModel):
    class Status(models.TextChoices):
        CHECKING = "checking", "AI is checking"
        REVIEW = "review", "Waiting for a manager"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="topups")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    receipt = models.FileField(upload_to="wallet/receipts/%Y/%m/")
    receipt_hash = models.CharField(max_length=64, db_index=True)
    mime_type = models.CharField(max_length=60, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CHECKING, db_index=True)
    ai_result = models.JSONField(default=dict, blank=True, help_text="What the AI read on the receipt and why")
    transaction_ref = models.CharField(max_length=120, blank=True, db_index=True,
                                       help_text="Bank transaction id read from the receipt (duplicate protection)")
    decided_by = models.CharField(max_length=120, blank=True, help_text="'ai' or the Telegram/staff reviewer")
    reject_reason = models.TextField(blank=True)
    telegram_chat_id = models.CharField(max_length=40, blank=True)
    telegram_message_id = models.BigIntegerField(null=True, blank=True)
    telegram_prompt_id = models.BigIntegerField(null=True, blank=True, help_text="'Write the reason' message id")
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def number(self) -> str:
        return str(self.pk).split("-")[0].upper()
