from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.choices import CHANNEL_CHOICES
from apps.common.models import BaseModel


class Conversation(BaseModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ENDED = "ended", "Ended"
        HANDOFF = "handoff", "Waiting for operator"
        CLOSED = "closed", "Closed"

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="conversations")
    contact = models.ForeignKey("bots.Contact", on_delete=models.CASCADE, related_name="conversations")
    channel = models.CharField(max_length=12, choices=CHANNEL_CHOICES)
    chat_id = models.CharField(max_length=64, blank=True, help_text="Group chat id; empty = private chat")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    current_node_id = models.CharField(max_length=120, blank=True)
    waiting = models.BooleanField(default=False)
    state = models.JSONField(default=dict, blank=True)
    flow_version = models.ForeignKey("flows.FlowVersion", on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="+")
    is_test = models.BooleanField(default=False)
    needs_human = models.BooleanField(default=False)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="assigned_conversations")
    message_count = models.PositiveIntegerField(default=0)
    last_message_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-last_message_at"]
        indexes = [
            models.Index(fields=["bot", "contact", "-last_message_at"]),
            models.Index(fields=["bot", "is_test", "-last_message_at"]),
            models.Index(fields=["bot", "needs_human"]),
        ]

    def __str__(self):
        return f"{self.bot_id} · {self.contact_id} ({self.status})"

    @property
    def delivery_chat_id(self) -> str:
        return self.chat_id or self.contact.external_id


class Message(models.Model):
    class Direction(models.TextChoices):
        IN = "in", "Incoming"
        OUT = "out", "Outgoing"

    class Sender(models.TextChoices):
        USER = "user", "User"
        BOT = "bot", "Bot"
        OPERATOR = "operator", "Operator"
        SYSTEM = "system", "System"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="messages")
    direction = models.CharField(max_length=3, choices=Direction.choices)
    sender = models.CharField(max_length=10, choices=Sender.choices)
    kind = models.CharField(max_length=10, default="text")
    text = models.TextField(blank=True)
    payload = models.JSONField(default=dict, blank=True)
    node_id = models.CharField(max_length=120, blank=True)
    ai_generated = models.BooleanField(default=False)
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="+")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["conversation", "created_at"]), models.Index(fields=["bot", "-created_at"])]


class Attachment(BaseModel):
    """A file / media / location / contact received from a user on any channel."""

    class Kind(models.TextChoices):
        PHOTO = "photo", "Photo"
        DOCUMENT = "document", "File"
        VOICE = "voice", "Voice message"
        AUDIO = "audio", "Audio"
        VIDEO = "video", "Video"
        LOCATION = "location", "Location"
        CONTACT = "contact", "Contact"
        STICKER = "sticker", "Sticker"
        OTHER = "other", "Other"

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="attachments")
    contact = models.ForeignKey("bots.Contact", on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="attachments")
    channel = models.CharField(max_length=12, choices=CHANNEL_CHOICES)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    file = models.FileField(upload_to="attachments/%Y/%m/", blank=True)
    external_id = models.CharField(max_length=600, blank=True, help_text="Telegram file_id / Meta media id / URL")
    file_name = models.CharField(max_length=255, blank=True)
    mime_type = models.CharField(max_length=120, blank=True)
    size = models.PositiveIntegerField(default=0)
    data = models.JSONField(default=dict, blank=True, help_text="transcript, latitude/longitude, phone…")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["bot", "-created_at"])]

    def as_value(self) -> dict:
        value = {"type": self.kind, "attachment_id": str(self.pk), "file_name": self.file_name}
        value.update({k: v for k, v in (self.data or {}).items() if k in ("transcript", "latitude", "longitude",
                                                                           "phone_number")})
        return value


class Order(BaseModel):
    """A payment requested inside a bot (Telegram Stars / card provider)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        REFUNDED = "refunded", "Refunded"
        CANCELED = "canceled", "Canceled"

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="orders")
    contact = models.ForeignKey("bots.Contact", on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="orders")
    conversation = models.ForeignKey(Conversation, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="orders")
    channel = models.CharField(max_length=12, choices=CHANNEL_CHOICES)
    title = models.CharField(max_length=200)
    description = models.CharField(max_length=500, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=4, default="XTR")
    minor_amount = models.PositiveBigIntegerField(default=0, help_text="Amount in the smallest currency unit")
    payload = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    provider = models.CharField(max_length=20, default="telegram_stars")
    telegram_charge_id = models.CharField(max_length=255, blank=True)
    provider_charge_id = models.CharField(max_length=255, blank=True)
    node_id = models.CharField(max_length=120, blank=True)
    data = models.JSONField(default=dict, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["bot", "status", "-created_at"])]

    def __str__(self):
        return f"{self.title} · {self.amount} {self.currency} ({self.status})"


class Broadcast(BaseModel):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        QUEUED = "queued", "Queued"
        SENDING = "sending", "Sending"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"
        CANCELED = "canceled", "Canceled"

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="broadcasts")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    text = models.TextField()
    image_url = models.URLField(max_length=1000, blank=True)
    link_buttons = models.JSONField(default=list, blank=True)
    channels = models.JSONField(default=list, blank=True, help_text='e.g. ["telegram", "whatsapp"]')
    segment = models.JSONField(default=dict, blank=True, help_text="Audience filter (tags, language, activity…)")
    scheduled_at = models.DateTimeField(null=True, blank=True, db_index=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    total = models.PositiveIntegerField(default=0)
    sent = models.PositiveIntegerField(default=0)
    failed = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    error = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at"]


class Sequence(BaseModel):
    """Automated message chain (drip / auto-funnel) sent over time."""

    class Trigger(models.TextChoices):
        MANUAL = "manual", "Manual / from a flow block"
        FIRST_MESSAGE = "first_message", "When a new contact writes for the first time"

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="sequences")
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=500, blank=True)
    trigger = models.CharField(max_length=16, choices=Trigger.choices, default=Trigger.MANUAL)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class SequenceStep(BaseModel):
    sequence = models.ForeignKey(Sequence, on_delete=models.CASCADE, related_name="steps")
    position = models.PositiveSmallIntegerField(default=0)
    delay_minutes = models.PositiveIntegerField(default=60, help_text="Wait after the previous step")
    text = models.TextField()
    image_url = models.URLField(max_length=1000, blank=True)
    link_buttons = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["position"]


class SequenceSubscription(BaseModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        STOPPED = "stopped", "Stopped"

    sequence = models.ForeignKey(Sequence, on_delete=models.CASCADE, related_name="subscriptions")
    contact = models.ForeignKey("bots.Contact", on_delete=models.CASCADE, related_name="sequence_subscriptions")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    next_step = models.PositiveSmallIntegerField(default=0)
    next_run_at = models.DateTimeField(null=True, blank=True)
    last_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["sequence", "contact"], name="uniq_sequence_contact")]
        indexes = [models.Index(fields=["status", "next_run_at"])]


class ProcessedUpdate(models.Model):
    """Telegram update de-duplication (Telegram may retry deliveries)."""

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="+")
    update_id = models.BigIntegerField()
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["bot", "update_id"], name="uniq_bot_update")]


class ProcessedEvent(models.Model):
    """De-duplication of string-keyed events (WhatsApp / Instagram message ids)."""

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="+")
    key = models.CharField(max_length=190)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["bot", "key"], name="uniq_bot_event")]


class BotEvent(models.Model):
    class Level(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        ERROR = "error", "Error"

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="events")
    level = models.CharField(max_length=8, choices=Level.choices, default=Level.INFO)
    code = models.CharField(max_length=64)
    message = models.CharField(max_length=500)
    data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["bot", "-created_at"])]
