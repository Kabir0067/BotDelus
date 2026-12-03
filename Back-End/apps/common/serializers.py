from rest_framework import serializers

from .i18n import get_request_language


class LangMixin:
    """Gives serializers `self.lang` (request language)."""

    @property
    def lang(self) -> str:
        return get_request_language(self.context.get("request"))


class DetailSerializer(serializers.Serializer):
    detail = serializers.CharField()


class ErrorBodySerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()
    fields = serializers.DictField(allow_null=True)
    status = serializers.IntegerField()
    request_id = serializers.CharField(allow_null=True)


class ErrorSerializer(serializers.Serializer):
    error = ErrorBodySerializer()


class LocalizedTextField(serializers.JSONField):
    """Accepts {"en": "...", "ru": "..."}."""


class EmptySerializer(serializers.Serializer):
    pass
