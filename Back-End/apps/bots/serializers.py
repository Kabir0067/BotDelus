from __future__ import annotations

import re

from django.conf import settings
from rest_framework import serializers

from apps.common.i18n import LANGUAGE_CHOICES
from apps.common.serializers import LangMixin

from .models import Bot, Contact, FAQEntry, KnowledgeSource, Lead

HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
WEB_SETTING_KEYS = {"title", "subtitle", "color", "position", "greeting", "avatar_url", "placeholder",
                    "show_branding", "open_on_load"}


class TelegramInfoSerializer(serializers.Serializer):
    connected = serializers.BooleanField()
    username = serializers.CharField(allow_blank=True)
    bot_id = serializers.IntegerField(allow_null=True)
    link = serializers.CharField(allow_null=True)
    webhook_active = serializers.BooleanField()
    last_error = serializers.CharField(allow_blank=True)
    connected_at = serializers.DateTimeField(allow_null=True)


class BotSerializer(serializers.ModelSerializer):
    is_live = serializers.BooleanField(read_only=True)
    published_version_number = serializers.IntegerField(source="published_version.number", read_only=True,
                                                        default=None)
    telegram = serializers.SerializerMethodField()
    embed_code = serializers.SerializerMethodField()
    contacts_count = serializers.IntegerField(read_only=True, default=None)
    leads_count = serializers.IntegerField(read_only=True, default=None)

    class Meta:
        model = Bot
        fields = (
            "id", "name", "description", "avatar_url", "language", "status", "is_live", "published_version_number",
            "published_at", "telegram", "web_enabled", "web_settings", "embed_code", "ai_enabled", "ai_mode",
            "ai_credential", "ai_model", "ai_strategy", "system_prompt", "ai_temperature", "ai_max_tokens",
            "ai_fallback_enabled", "ai_use_knowledge", "ai_fallback_to_platform", "group_mode", "voice_transcription",
            "telegram_payments_enabled", "channels", "contacts_count", "leads_count", "last_activity_at", "created_at",
            "updated_at",
        )
        read_only_fields = fields

    telegram_payments_enabled = serializers.SerializerMethodField()
    channels = serializers.SerializerMethodField()

    def get_telegram_payments_enabled(self, obj) -> bool:
        return bool(obj.telegram_payment_token_encrypted)

    def get_channels(self, obj) -> list[str]:
        active = ["web"] if obj.web_enabled else []
        if obj.telegram_connected:
            active.append("telegram")
        active += [c.kind for c in obj.channel_connections.all() if c.is_active]
        return active

    def get_telegram(self, obj) -> TelegramInfoSerializer:
        return {
            "connected": obj.telegram_connected,
            "username": obj.telegram_username,
            "bot_id": obj.telegram_bot_id,
            "link": f"https://t.me/{obj.telegram_username}" if obj.telegram_username else None,
            "webhook_active": obj.webhook_active,
            "last_error": obj.last_webhook_error,
            "connected_at": obj.telegram_connected_at,
        }

    def get_embed_code(self, obj) -> str:
        return f'<script src="{settings.BACKEND_URL}/widget/{obj.pk}.js" async></script>'


class BotCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    language = serializers.ChoiceField(choices=Bot.Language.choices, required=False)
    template = serializers.SlugField(required=False, allow_blank=True, help_text="Optional template slug")


class BotUpdateSerializer(LangMixin, serializers.ModelSerializer):
    ai_temperature = serializers.FloatField(min_value=0, max_value=1.5, required=False)
    ai_max_tokens = serializers.IntegerField(min_value=50, max_value=4000, required=False)
    telegram_payment_token = serializers.CharField(write_only=True, required=False, allow_blank=True, max_length=200,
                                                   help_text="Card payments provider token from @BotFather → Payments. "
                                                             "Empty string removes it. Stars (XTR) need no token.")

    class Meta:
        model = Bot
        fields = ("name", "description", "avatar_url", "language", "web_enabled", "web_settings", "ai_enabled",
                  "ai_mode", "ai_credential", "ai_model", "ai_strategy", "system_prompt", "ai_temperature",
                  "ai_max_tokens", "ai_fallback_enabled", "ai_use_knowledge", "ai_fallback_to_platform", "group_mode",
                  "voice_transcription", "telegram_payment_token")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        workspace = getattr(request, "workspace", None)
        if workspace is not None:
            from apps.ai.models import AICredential

            self.fields["ai_credential"].queryset = AICredential.objects.filter(workspace=workspace)

    def validate_web_settings(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Must be an object.")
        clean = {k: v for k, v in value.items() if k in WEB_SETTING_KEYS}
        color = clean.get("color")
        if color and not HEX_COLOR.match(str(color)):
            raise serializers.ValidationError({"color": "Use a HEX color like #5b4cf0."})
        if clean.get("position") not in (None, "left", "right"):
            raise serializers.ValidationError({"position": "left or right"})
        for key, item in clean.items():
            if isinstance(item, str) and len(item) > 500:
                raise serializers.ValidationError({key: "Too long."})
        return clean

    def validate_group_mode(self, value):
        if value != Bot.GroupMode.OFF:
            from apps.billing.services import require_feature

            require_feature(self.instance.workspace, "groups")
        return value

    def update(self, instance, validated_data):
        if "telegram_payment_token" in validated_data:
            instance.set_payment_token(validated_data.pop("telegram_payment_token"))
        return super().update(instance, validated_data)

    def validate_system_prompt(self, value):
        if len(value) > 8000:
            raise serializers.ValidationError("Max 8000 characters.")
        return value

    def validate(self, attrs):
        from apps.billing.services import has_feature
        from apps.common.exceptions import AppError

        bot = self.instance
        mode = attrs.get("ai_mode", getattr(bot, "ai_mode", Bot.AIMode.PLATFORM))
        if mode == Bot.AIMode.CREDENTIAL:
            if not has_feature(bot.workspace, "custom_ai"):
                from apps.billing.services import require_feature

                require_feature(bot.workspace, "custom_ai")
            if not (attrs.get("ai_credential") or getattr(bot, "ai_credential_id", None)):
                raise AppError("ai.credential_required", field="ai_credential")
        settings_value = attrs.get("web_settings")
        if settings_value and settings_value.get("show_branding") is False and not has_feature(bot.workspace,
                                                                                                 "remove_branding"):
            settings_value["show_branding"] = True
        return attrs


class MagicBuildSerializer(serializers.Serializer):
    description = serializers.CharField(min_length=10, max_length=4000,
                                        help_text="Describe your business and what the bot should do")
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)
    name = serializers.CharField(max_length=120, required=False, allow_blank=True)


class MagicBuildResponseSerializer(serializers.Serializer):
    bot = BotSerializer()
    source = serializers.CharField(help_text="'ai' or 'template:<slug>' when AI was unavailable")


class FromTemplateSerializer(serializers.Serializer):
    template = serializers.SlugField()
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)
    name = serializers.CharField(max_length=120, required=False, allow_blank=True)


class TelegramTokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=100, help_text="Token from @BotFather")


class TelegramVerifyResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField()
    link = serializers.CharField()


class AITestSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000)


class AITestResponseSerializer(serializers.Serializer):
    reply = serializers.CharField()
    source = serializers.CharField()
    used_knowledge = serializers.BooleanField()
    latency_ms = serializers.IntegerField()


class KnowledgeSourceSerializer(serializers.ModelSerializer):
    preview = serializers.SerializerMethodField()

    class Meta:
        model = KnowledgeSource
        fields = ("id", "kind", "title", "url", "file_name", "status", "error", "characters", "chunks_count",
                  "preview", "created_at", "updated_at")

    def get_preview(self, obj) -> str:
        return (obj.content or "")[:300]


class KnowledgeTextSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    content = serializers.CharField(max_length=400_000)


class KnowledgeURLSerializer(serializers.Serializer):
    url = serializers.URLField(max_length=1000)
    title = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class KnowledgeFileSerializer(serializers.Serializer):
    file = serializers.FileField()
    title = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class KnowledgeSearchSerializer(serializers.Serializer):
    query = serializers.CharField(max_length=1000)


class KnowledgeSearchResultSerializer(serializers.Serializer):
    faq = serializers.ListField(child=serializers.DictField())
    chunks = serializers.ListField(child=serializers.DictField())


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQEntry
        fields = ("id", "question", "answer", "is_active", "hits", "created_at")
        read_only_fields = ("id", "hits", "created_at")


class FAQBulkSerializer(serializers.Serializer):
    items = serializers.ListField(child=serializers.DictField(), min_length=1, max_length=200,
                                  help_text='[{"question": "...", "answer": "..."}]')
    replace = serializers.BooleanField(default=False)


class ContactSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = Contact
        fields = ("id", "channel", "external_id", "display_name", "first_name", "last_name", "username",
                  "language_code", "phone", "email", "variables", "tags", "is_blocked", "messages_count",
                  "first_seen_at", "last_seen_at")
        read_only_fields = fields


class ContactUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contact
        fields = ("tags", "phone", "email")


class LeadSerializer(serializers.ModelSerializer):
    contact = ContactSerializer(read_only=True)

    class Meta:
        model = Lead
        fields = ("id", "title", "data", "status", "notes", "channel", "contact", "created_at", "updated_at")
        read_only_fields = ("id", "title", "data", "channel", "contact", "created_at", "updated_at")
