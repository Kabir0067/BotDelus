from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.encryption import decrypt_secret, encrypt_secret, mask_secret
from apps.common.i18n import LANGUAGE_CHOICES
from apps.common.models import BaseModel

PLATFORM_PROVIDER_CHOICES = [("groq", "Groq"), ("openrouter", "OpenRouter"), ("gemini", "Google Gemini")]


class AIModel(BaseModel):
    """Platform model catalogue (free Groq/OpenRouter models), auto-synced and health-tracked."""

    provider = models.CharField(max_length=20, choices=PLATFORM_PROVIDER_CHOICES)
    model_id = models.CharField(max_length=200)
    display_name = models.CharField(max_length=200, blank=True)
    context_window = models.PositiveIntegerField(default=32768)
    score = models.PositiveSmallIntegerField(default=60, help_text="Strength 0-100: higher is tried first")
    speed = models.PositiveSmallIntegerField(default=60, help_text="Relative speed 0-100")
    is_free = models.BooleanField(default=True)
    is_available = models.BooleanField(default=True, help_text="Exists at the provider (auto)")
    is_enabled = models.BooleanField(default=True, help_text="Admin switch")
    score_locked = models.BooleanField(default=False, help_text="Keep manual score on sync")
    supports_vision = models.BooleanField(default=False)
    blocked_until = models.DateTimeField(null=True, blank=True,
                                         help_text="Skipped until this time (quota exhausted / no free tier on our keys)")
    source = models.CharField(max_length=10, default="seed")
    success_count = models.PositiveBigIntegerField(default=0)
    failure_count = models.PositiveBigIntegerField(default=0)
    avg_latency_ms = models.PositiveIntegerField(default=0)
    last_success_at = models.DateTimeField(null=True, blank=True)
    last_failure_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=500, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    meta = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-score", "-speed"]
        constraints = [models.UniqueConstraint(fields=["provider", "model_id"], name="uniq_ai_model")]
        indexes = [models.Index(fields=["is_enabled", "is_available", "-score"])]

    def __str__(self):
        return f"{self.provider}:{self.model_id} ({self.score})"


class AIRequestLog(models.Model):
    class Status(models.TextChoices):
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"

    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name="ai_requests")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="ai_requests")
    bot = models.ForeignKey("bots.Bot", on_delete=models.SET_NULL, null=True, blank=True, related_name="ai_requests")
    feature = models.CharField(max_length=32, db_index=True)
    provider = models.CharField(max_length=32, blank=True)
    model_id = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices)
    attempts = models.PositiveSmallIntegerField(default=1)
    prompt_tokens = models.PositiveIntegerField(default=0)
    completion_tokens = models.PositiveIntegerField(default=0)
    latency_ms = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=500, blank=True)
    trace = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["workspace", "-created_at"]),
            models.Index(fields=["provider", "model_id", "-created_at"]),
        ]


class AICredential(BaseModel):
    """Customer's own AI provider key (OpenAI, Anthropic, Gemini, …) — encrypted at rest."""

    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="ai_credentials")
    provider = models.CharField(max_length=24)
    name = models.CharField(max_length=80)
    api_key_encrypted = models.TextField()
    base_url = models.URLField(max_length=300, blank=True)
    default_model = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    last_tested_at = models.DateTimeField(null=True, blank=True)
    last_test_ok = models.BooleanField(null=True)
    last_error = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.provider})"

    def set_api_key(self, value: str):
        self.api_key_encrypted = encrypt_secret(value.strip())

    def get_api_key(self) -> str:
        return decrypt_secret(self.api_key_encrypted)

    @property
    def masked_key(self) -> str:
        return mask_secret(self.get_api_key())


class AssistantThread(BaseModel):
    class Mode(models.TextChoices):
        GUIDE = "guide", "Platform guide"
        TUTOR = "tutor", "AI tutor"
        IDEAS = "ideas", "Idea brainstorm"
        COPYWRITER = "copywriter", "Copywriter"
        ANALYST = "analyst", "Analyst"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assistant_threads")
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, null=True, blank=True,
                                  related_name="assistant_threads")
    title = models.CharField(max_length=160, blank=True)
    mode = models.CharField(max_length=12, choices=Mode.choices, default=Mode.GUIDE)
    language = models.CharField(max_length=2, choices=LANGUAGE_CHOICES, default="en")
    context = models.JSONField(default=dict, blank=True, help_text="e.g. {'bot_id': ..., 'lesson_id': ...}")
    message_count = models.PositiveIntegerField(default=0)
    last_message_at = models.DateTimeField(null=True, blank=True)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["-last_message_at", "-created_at"]
        indexes = [models.Index(fields=["user", "is_archived", "-last_message_at"])]

    def __str__(self):
        return self.title or str(self.pk)


class AssistantMessage(BaseModel):
    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    thread = models.ForeignKey(AssistantThread, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=Role.choices)
    content = models.TextField()
    provider = models.CharField(max_length=32, blank=True)
    model_id = models.CharField(max_length=200, blank=True)
    tokens = models.PositiveIntegerField(default=0)
    is_fallback = models.BooleanField(default=False)
    suggestions = models.JSONField(default=list, blank=True)
    feedback = models.SmallIntegerField(null=True, blank=True, help_text="1 = helpful, -1 = not helpful")

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["thread", "created_at"])]


class IdeaSession(BaseModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="idea_sessions")
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, null=True, blank=True,
                                  related_name="idea_sessions")
    brief = models.JSONField(default=dict)
    ideas = models.JSONField(default=list)
    language = models.CharField(max_length=2, choices=LANGUAGE_CHOICES, default="en")
    source = models.CharField(max_length=10, default="ai")
    model_id = models.CharField(max_length=200, blank=True)
    is_favorite = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]


class AgentSession(BaseModel):
    """A conversation with BotDelus Architect — the agent that designs, builds, connects and launches a bot."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="agent_sessions")
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="agent_sessions")
    bot = models.ForeignKey("bots.Bot", on_delete=models.SET_NULL, null=True, blank=True, related_name="agent_sessions")
    title = models.CharField(max_length=160, blank=True)
    language = models.CharField(max_length=2, choices=LANGUAGE_CHOICES, default="en",
                                help_text="Language of the bot being built")
    facts = models.JSONField(default=dict, blank=True, help_text="What the agent learned about the business")
    spec = models.JSONField(null=True, blank=True, help_text="Current bot design (compiled into the flow)")
    flow_revision = models.PositiveIntegerField(null=True, blank=True,
                                                help_text="Flow revision produced by the agent (detects manual edits)")
    state = models.JSONField(default=dict, blank=True, help_text="Encrypted pending secrets and internal flags")
    messages = models.JSONField(default=list, blank=True)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["user", "workspace", "-updated_at"])]

    def __str__(self):
        return self.title or str(self.pk)
