from __future__ import annotations

import json
import logging

from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bots.views import BotScoped
from apps.common.exceptions import AppError
from apps.common.messages import t
from apps.common.serializers import DetailSerializer

from . import meta, services
from .models import ChannelConnection

logger = logging.getLogger("botdelus.channels")
TAG = ["Bots"]


class ChannelSerializer(serializers.ModelSerializer):
    webhook_url = serializers.SerializerMethodField()
    masked_token = serializers.CharField(read_only=True)

    class Meta:
        model = ChannelConnection
        fields = ("id", "kind", "external_id", "display_name", "is_active", "webhook_url", "verify_token",
                  "masked_token", "last_error", "last_event_at", "created_at")

    def get_webhook_url(self, obj) -> str:
        return services.webhook_url(obj)


class ChannelConnectSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ChannelConnection.Kind.choices)
    external_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default="",
                                        help_text="WhatsApp: Phone number ID. Instagram: optional (detected)")
    access_token = serializers.CharField(max_length=1000, help_text="Permanent access token")
    app_secret = serializers.CharField(max_length=200, help_text="Meta App Secret (verifies webhook signatures)")

    def validate(self, attrs):
        if attrs["kind"] == "whatsapp" and not attrs.get("external_id"):
            raise serializers.ValidationError({"external_id": "Phone number ID is required for WhatsApp."})
        return attrs


class ChannelListView(BotScoped, APIView):
    write_role = "admin"

    @extend_schema(tags=TAG, summary="WhatsApp / Instagram channels of a bot", responses={200: ChannelSerializer(many=True)})
    def get(self, request, bot_id):
        return Response(ChannelSerializer(ChannelConnection.objects.filter(bot=self.get_bot(), is_active=True),
                                          many=True).data)

    @extend_schema(tags=TAG, summary="Connect WhatsApp Cloud API or Instagram Direct", request=ChannelConnectSerializer,
                   responses={201: ChannelSerializer},
                   description="After connecting, paste `webhook_url` and `verify_token` into the Meta app "
                               "(Webhooks → messages).")
    def post(self, request, bot_id):
        serializer = ChannelConnectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        connection = services.connect(self.get_bot(), user=request.user, **serializer.validated_data)
        return Response(ChannelSerializer(connection).data, status=status.HTTP_201_CREATED)


class ChannelDetailView(BotScoped, APIView):
    write_role = "admin"

    def _connection(self) -> ChannelConnection:
        connection = ChannelConnection.objects.filter(bot=self.get_bot(), pk=self.kwargs["channel_id"]).first()
        if connection is None:
            raise AppError("channels.not_found", 404)
        return connection

    @extend_schema(tags=TAG, summary="Channel details", responses={200: ChannelSerializer})
    def get(self, request, bot_id, channel_id):
        return Response(ChannelSerializer(self._connection()).data)

    @extend_schema(tags=TAG, summary="Disconnect channel", responses={200: DetailSerializer})
    def delete(self, request, bot_id, channel_id):
        connection = self._connection()
        connection.is_active = False
        connection.save(update_fields=["is_active", "updated_at"])
        return Response({"detail": t("common.deleted", self.lang)})


@csrf_exempt
def meta_webhook(request, connection_id):
    connection = ChannelConnection.objects.filter(pk=connection_id, is_active=True).first()
    if connection is None:
        return JsonResponse({"ok": False}, status=404)
    if request.method == "GET":
        if (request.GET.get("hub.mode") == "subscribe"
                and request.GET.get("hub.verify_token") == connection.verify_token):
            return HttpResponse(request.GET.get("hub.challenge", ""), content_type="text/plain")
        return HttpResponse("forbidden", status=403)
    if request.method != "POST":
        return HttpResponse(status=405)
    if not meta.verify_signature(connection.get_app_secret(), request.body,
                                 request.headers.get("X-Hub-Signature-256", "")):
        return JsonResponse({"ok": False}, status=403)
    try:
        payload = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"ok": True})
    from .tasks import process_meta_event

    try:
        process_meta_event.delay(str(connection.pk), payload)
    except Exception:  # never make Meta retry because of our bug
        logger.exception("Meta event failed for connection %s", connection.pk)
    return JsonResponse({"ok": True})
