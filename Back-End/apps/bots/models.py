from __future__ import annotations

import secrets

from django.conf import settings
from django.db import models

from apps.common.choices import AI_STRATEGY_CHOICES, CHANNEL_CHOICES
from apps.common.encryption import decrypt_secret, encrypt_secret
from apps.common.models import BaseModel, SoftDeleteModel


def _webhook_secret() -> str:
    return secrets.token_urlsafe(32)


class Bot(BaseModel, SoftDeleteModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        ERROR = "error", "Error"

    class Language(models.TextChoices):
        EN = "en", "English"
        RU = "ru", "Русский"
        TG = "tg", "Тоҷикӣ"
        AUTO = "auto", "Auto (by user)"

    class AIMode(models.TextChoices):
        PLATFORM = "platform", "BotDelus AI (free, automatic)"
        CREDENTIAL = "credential", "Own API key"

    class GroupMode(models.TextChoices):
        OFF = "off", "Private chats only"
        MENTIONS = "mentions", "Groups: answer mentions, replies and commands"
        ALL = "all", "Groups: answer every message"

    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="bots")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                   related_name="created_bots")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    avatar_url = models.URLField(max_length=600, blank=True)
    language = models.CharField(max_length=4, choices=Language.choices, default=Language.EN)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    published_version = models.ForeignKey("flows.FlowVersion", on_delete=models.SET_NULL, null=True, blank=True,
                                          related_name="+")
    published_at = models.DateTimeField(null=True, blank=True)

    # Telegram
    telegram_token_encrypted = models.TextField(blank=True)
    telegram_bot_id = models.BigIntegerField(null=True, blank=True)
    telegram_username = models.CharField(max_length=64, blank=True)
    telegram_connected_at = models.DateTimeField(null=True, blank=True)
    webhook_secret = models.CharField(max_length=64, default=_webhook_secret)
    webhook_active = models.BooleanField(default=False)
    last_webhook_error = models.CharField(max_length=500, blank=True)
    telegram_payment_token_encrypted = models.TextField(blank=True, help_text="Provider token for card payments")
    group_mode = models.CharField(max_length=10, choices=GroupMode.choices, default=GroupMode.OFF)
    telegram_commands = models.JSONField(default=list, blank=True, help_text='Command menu [{command, description}]')
    telegram_description = models.TextField(blank=True, max_length=512, help_text='“What can this bot do?” text')
    telegram_short_description = models.CharField(blank=True, max_length=120, help_text='Shown on the bot profile')
    voice_transcription = models.BooleanField(default=True, help_text="Turn voice messages into text")

    # Web widget
    web_enabled = models.BooleanField(default=False)
    web_settings = models.JSONField(default=dict, blank=True)

    # AI
    ai_enabled = models.BooleanField(default=True)
    ai_mode = models.CharField(max_length=12, choices=AIMode.choices, default=AIMode.PLATFORM)
    ai_credential = models.ForeignKey("ai.AICredential", on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name="bots")
    ai_model = models.CharField(max_length=200, blank=True)
    ai_strategy = models.CharField(max_length=10, choices=AI_STRATEGY_CHOICES, default="quality")
    system_prompt = models.TextField(blank=True)
    ai_temperature = models.FloatField(default=0.4)
    ai_max_tokens = models.PositiveIntegerField(default=800)
    ai_fallback_enabled = models.BooleanField(default=True, help_text="AI answers messages the flow does not handle")
    ai_use_knowledge = models.BooleanField(default=True)
    ai_fallback_to_platform = models.BooleanField(default=True, help_text="If own key fails, use BotDelus AI")

    knowledge_version = models.PositiveIntegerField(default=0)
    last_activity_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["workspace", "deleted_at", "-created_at"])]
        constraints = [
            models.UniqueConstraint(fields=["telegram_bot_id"],
                                    condition=models.Q(deleted_at__isnull=True, telegram_bot_id__isnull=False),
                                    name="uniq_live_telegram_bot"),
        ]

    def __str__(self):
        return self.name

    def set_telegram_token(self, token: str):
        self.telegram_token_encrypted = encrypt_secret(token.strip()) if token else ""

    def get_telegram_token(self) -> str:
        return decrypt_secret(self.telegram_token_encrypted)

    def set_payment_token(self, token: str):
        self.telegram_payment_token_encrypted = encrypt_secret(token.strip()) if token else ""

    def get_payment_token(self) -> str:
        return decrypt_secret(self.telegram_payment_token_encrypted)

    @property
    def telegram_connected(self) -> bool:
        return bool(self.telegram_token_encrypted and self.telegram_bot_id)

    @property
    def is_live(self) -> bool:
        return self.status == self.Status.ACTIVE and self.published_version_id is not None

    def resolved_language(self, user_locale: str | None = None) -> str:
        if self.language == self.Language.AUTO:
            from apps.common.i18n import language_from_locale

            return language_from_locale(user_locale)
        return self.language


class KnowledgeSource(BaseModel):
    class Kind(models.TextChoices):
        TEXT = "text", "Text"
        URL = "url", "Web page"
        FILE = "file", "File"

    class Status(models.TextChoices):
        PENDING = "pending", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="knowledge_sources")
    kind = models.CharField(max_length=8, choices=Kind.choices)
    title = models.CharField(max_length=200)
    url = models.URLField(max_length=1000, blank=True)
    file_name = models.CharField(max_length=255, blank=True)
    content = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    error = models.CharField(max_length=500, blank=True)
    characters = models.PositiveIntegerField(default=0)
    chunks_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["bot", "status"])]

    def __str__(self):
        return self.title


class KnowledgeChunk(models.Model):
    source = models.ForeignKey(KnowledgeSource, on_delete=models.CASCADE, related_name="chunks")
    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="knowledge_chunks")
    position = models.PositiveIntegerField(default=0)
    content = models.TextField()
    terms = models.JSONField(default=dict)
    length = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["source_id", "position"]
        indexes = [models.Index(fields=["bot"])]


class FAQEntry(BaseModel):
    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="faq_entries")
    question = models.CharField(max_length=500)
    answer = models.TextField()
    is_active = models.BooleanField(default=True)
    hits = models.PositiveIntegerField(default=0)
    terms = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["bot", "is_active"])]

    def __str__(self):
        return self.question


class Contact(BaseModel):
    """A person who talked to a bot (Telegram user, website visitor, playground tester)."""

    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="contacts")
    channel = models.CharField(max_length=12, choices=CHANNEL_CHOICES)
    external_id = models.CharField(max_length=128)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    username = models.CharField(max_length=150, blank=True)
    language_code = models.CharField(max_length=12, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    variables = models.JSONField(default=dict, blank=True)
    tags = models.JSONField(default=list, blank=True)
    is_blocked = models.BooleanField(default=False, help_text="The user blocked the bot")
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(null=True, blank=True, db_index=True)
    messages_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-last_seen_at"]
        constraints = [models.UniqueConstraint(fields=["bot", "channel", "external_id"], name="uniq_bot_contact")]
        indexes = [models.Index(fields=["bot", "-last_seen_at"]), models.Index(fields=["bot", "channel"])]

    def __str__(self):
        return self.display_name

    @property
    def display_name(self) -> str:
        full = f"{self.first_name} {self.last_name}".strip()
        return full or (f"@{self.username}" if self.username else self.external_id[:12])


class Lead(BaseModel):
    class Status(models.TextChoices):
        NEW = "new", "New"
        IN_PROGRESS = "in_progress", "In progress"
        WON = "won", "Won"
        LOST = "lost", "Lost"

    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="leads")
    contact = models.ForeignKey(Contact, on_delete=models.SET_NULL, null=True, blank=True, related_name="leads")
    title = models.CharField(max_length=200, blank=True)
    data = models.JSONField(default=dict)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW, db_index=True)
    notes = models.TextField(blank=True)
    channel = models.CharField(max_length=12, choices=CHANNEL_CHOICES, blank=True)
    node_id = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["bot", "status", "-created_at"])]

    def __str__(self):
        return self.title or str(self.pk)
