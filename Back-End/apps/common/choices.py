from django.db import models


class Channel(models.TextChoices):
    TELEGRAM = "telegram", "Telegram"
    WHATSAPP = "whatsapp", "WhatsApp"
    INSTAGRAM = "instagram", "Instagram"
    WEB = "web", "Web widget"
    PLAYGROUND = "playground", "Playground"


# Channels that can receive messages the bot sends first (broadcasts, sequences, operator replies).
PUSH_CHANNELS = ("telegram", "whatsapp", "instagram")
# Meta only allows free-form messages within 24 hours after the user's last message.
META_CHANNELS = ("whatsapp", "instagram")


CHANNEL_CHOICES = Channel.choices


class AIStrategy(models.TextChoices):
    QUALITY = "quality", "Best quality first"
    FAST = "fast", "Fastest first"


AI_STRATEGY_CHOICES = AIStrategy.choices
