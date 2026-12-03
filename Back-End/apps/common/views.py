from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView


def health(request):
    checks = {"database": "ok", "cache": "ok"}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:  # pragma: no cover
        checks["database"] = "error"
    try:
        cache.set("health:ping", 1, 5)
        if cache.get("health:ping") != 1:
            checks["cache"] = "error"
    except Exception:  # pragma: no cover
        checks["cache"] = "error"
    ok = all(v == "ok" for v in checks.values())
    return JsonResponse({"status": "ok" if ok else "degraded", "service": "botdelus-api",
                         "version": settings.APP_VERSION, **checks}, status=200 if ok else 503)


class MetaSerializer(serializers.Serializer):
    name = serializers.CharField()
    version = serializers.CharField()
    languages = serializers.ListField(child=serializers.DictField())
    auth = serializers.DictField()
    ai = serializers.DictField()
    limits = serializers.DictField()
    links = serializers.DictField()


class MetaView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []

    @extend_schema(tags=["Meta"], summary="Public platform metadata for the frontend", auth=[],
                   responses={200: MetaSerializer})
    def get(self, request):
        from apps.ai.services import platform_status

        status = platform_status()
        return Response({
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "languages": [{"code": "en", "name": "English"}, {"code": "ru", "name": "Русский"},
                          {"code": "tg", "name": "Тоҷикӣ"}],
            "auth": {
                "google": {"enabled": bool(settings.GOOGLE_CLIENT_ID), "client_id": settings.GOOGLE_CLIENT_ID},
                "email_verification_required": settings.REQUIRE_EMAIL_VERIFICATION,
                "otp_length": settings.OTP_LENGTH,
                "otp_ttl_seconds": settings.OTP_TTL_MINUTES * 60,
                "password_min_length": 8,
            },
            "ai": {"enabled": status["enabled"], "models_available": status["models_available"]},
            "limits": {"knowledge_max_file_mb": settings.KNOWLEDGE_MAX_FILE_MB},
            "links": {"swagger": "/api/docs/", "redoc": "/api/redoc/", "schema": "/api/schema/"},
        })
