from rest_framework import serializers

from apps.common.i18n import LANGUAGE_CHOICES

from .byo import PROVIDER_CHOICES
from .models import AICredential, AssistantMessage, AssistantThread, IdeaSession
from .tools import TEXT_ACTIONS


class PlatformStatusSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    providers = serializers.ListField(child=serializers.CharField())
    models_available = serializers.IntegerField()


class ThreadSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistantThread
        fields = ("id", "title", "mode", "language", "context", "message_count", "last_message_at", "is_archived",
                  "created_at")
        read_only_fields = ("id", "message_count", "last_message_at", "created_at")


class ThreadCreateSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=AssistantThread.Mode.choices, default=AssistantThread.Mode.GUIDE)
    title = serializers.CharField(max_length=160, required=False, allow_blank=True, default="")
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)
    context = serializers.DictField(required=False, default=dict, help_text='{"bot_id": "...", "lesson_id": "..."}')


class ThreadUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=160, required=False)
    is_archived = serializers.BooleanField(required=False)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)


class AssistantMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistantMessage
        fields = ("id", "role", "content", "is_fallback", "suggestions", "feedback", "created_at")


class SendMessageSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=8000)
    stream = serializers.BooleanField(default=False, help_text="true → Server-Sent Events (text/event-stream)")


class ExchangeSerializer(serializers.Serializer):
    thread = ThreadSerializer()
    user_message = AssistantMessageSerializer()
    answer = AssistantMessageSerializer()


class AskSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=8000)
    mode = serializers.ChoiceField(choices=AssistantThread.Mode.choices, default=AssistantThread.Mode.GUIDE)
    thread_id = serializers.UUIDField(required=False, allow_null=True)
    context = serializers.DictField(required=False, default=dict)


class FeedbackSerializer(serializers.Serializer):
    value = serializers.ChoiceField(choices=[1, -1])


class SuggestionsSerializer(serializers.Serializer):
    mode = serializers.CharField()
    suggestions = serializers.ListField(child=serializers.CharField())


class IdeaBriefSerializer(serializers.Serializer):
    industry = serializers.CharField(max_length=200, help_text="e.g. coffee shop, dental clinic")
    goal = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")
    audience = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")
    channel = serializers.ChoiceField(choices=["telegram", "web", "both"], default="both")
    tone = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    details = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    count = serializers.IntegerField(min_value=1, max_value=6, default=3)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)


class IdeaSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = IdeaSession
        fields = ("id", "brief", "ideas", "language", "source", "is_favorite", "created_at")
        read_only_fields = ("id", "brief", "ideas", "language", "source", "created_at")


class IdeaBuildSerializer(serializers.Serializer):
    index = serializers.IntegerField(min_value=0, default=0)
    name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")


class InspirationSerializer(serializers.Serializer):
    industries = serializers.ListField(child=serializers.DictField())
    goals = serializers.ListField(child=serializers.DictField())


class TextToolSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=TEXT_ACTIONS)
    text = serializers.CharField(max_length=6000)
    target_language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)


class TextToolResultSerializer(serializers.Serializer):
    result = serializers.CharField()


class FAQToolSerializer(serializers.Serializer):
    business = serializers.CharField(max_length=3000)
    count = serializers.IntegerField(min_value=1, max_value=20, default=8)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)


class FAQToolResultSerializer(serializers.Serializer):
    faq = serializers.ListField(child=serializers.DictField())


class SystemPromptToolSerializer(serializers.Serializer):
    business = serializers.CharField(max_length=3000)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)


class SystemPromptResultSerializer(serializers.Serializer):
    prompt = serializers.CharField()


class ProviderPresetSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    style = serializers.CharField()
    base_url = serializers.CharField(allow_blank=True)
    keys_url = serializers.CharField(allow_blank=True)
    suggested_models = serializers.ListField(child=serializers.CharField())


class CredentialSerializer(serializers.ModelSerializer):
    api_key = serializers.CharField(write_only=True, required=True, max_length=500)
    masked_key = serializers.CharField(read_only=True)
    provider = serializers.ChoiceField(choices=PROVIDER_CHOICES)

    class Meta:
        model = AICredential
        fields = ("id", "provider", "name", "api_key", "masked_key", "base_url", "default_model", "is_active",
                  "last_tested_at", "last_test_ok", "last_error", "created_at")
        read_only_fields = ("id", "masked_key", "last_tested_at", "last_test_ok", "last_error", "created_at")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance is not None:
            self.fields["api_key"].required = False

    def validate(self, attrs):
        from apps.common.net import validate_public_url

        provider = attrs.get("provider", getattr(self.instance, "provider", ""))
        base_url = attrs.get("base_url", getattr(self.instance, "base_url", ""))
        if provider == "custom" and not base_url:
            raise serializers.ValidationError({"base_url": "Required for a custom provider."})
        if base_url:
            attrs["base_url"] = validate_public_url(base_url, https_only=True).rstrip("/")
        return attrs

    def create(self, validated_data):
        api_key = validated_data.pop("api_key")
        credential = AICredential(**validated_data)
        credential.set_api_key(api_key)
        credential.save()
        return credential

    def update(self, instance, validated_data):
        api_key = validated_data.pop("api_key", None)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        if api_key:
            instance.set_api_key(api_key)
        instance.save()
        return instance


class CredentialTestSerializer(serializers.Serializer):
    model = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class CredentialTestResultSerializer(serializers.Serializer):
    ok = serializers.BooleanField()
    error = serializers.CharField(allow_blank=True)
    latency_ms = serializers.IntegerField()
    model = serializers.CharField(allow_blank=True)


class ModelListSerializer(serializers.Serializer):
    models = serializers.ListField(child=serializers.CharField())
