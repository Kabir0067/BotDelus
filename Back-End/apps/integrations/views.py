from __future__ import annotations

from urllib.parse import urlencode

from django.conf import settings
from django.core import signing
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.services import require_feature
from apps.bots.views import WorkspaceScoped
from apps.common.exceptions import AppError
from apps.common.i18n import L, localized
from apps.common.messages import t
from apps.common.serializers import DetailSerializer

from . import connectors, services
from .models import EVENTS, Integration, IntegrationDelivery

TAG = ["Integrations"]
STATE_SALT = "botdelus.gsheets-state"

CATALOG = [
    {"kind": "google_sheets", "name": "Google Sheets", "icon": "sheet",
     "description": L("Every new lead or payment becomes a row in your spreadsheet.",
                      "Каждая новая заявка или оплата — новая строка в вашей таблице.",
                      "Ҳар дархост ё пардохти нав сатри нав дар ҷадвали шумо мешавад."),
     "config": ["spreadsheet_id", "sheet_name", "columns"], "secrets": ["service_account (JSON) or Google connect"]},
    {"kind": "bitrix24", "name": "Bitrix24", "icon": "briefcase",
     "description": L("Creates leads in Bitrix24 CRM via an incoming webhook.",
                      "Создаёт лиды в Bitrix24 через входящий вебхук.",
                      "Дар Bitrix24 CRM тавассути вебхук дархост (лид) месозад."),
     "config": ["source_id", "assigned_by_id"], "secrets": ["webhook_url"]},
    {"kind": "amocrm", "name": "amoCRM / Kommo", "icon": "briefcase",
     "description": L("Creates deals with contacts in amoCRM (long-lived token).",
                      "Создаёт сделки с контактами в amoCRM (долгосрочный токен).",
                      "Дар amoCRM муомила бо муштарӣ месозад (токени дарозмуддат)."),
     "config": ["subdomain", "domain", "pipeline_id"], "secrets": ["access_token"]},
    {"kind": "webhook", "name": "Webhook", "icon": "webhook",
     "description": L("Sends signed JSON to any URL: Zapier, Make, n8n, your CRM.",
                      "Отправляет подписанный JSON на любой URL: Zapier, Make, n8n, ваша CRM.",
                      "JSON-и имзошударо ба ҳар URL мефиристад: Zapier, Make, n8n, CRM-и шумо."),
     "config": ["url"], "secrets": ["signing_secret (generated)"]},
]


class IntegrationSerializer(serializers.ModelSerializer):
    info = serializers.SerializerMethodField()

    class Meta:
        model = Integration
        fields = ("id", "kind", "name", "config", "events", "bot_ids", "is_active", "info", "last_status",
                  "last_error", "last_success_at", "created_at")

    def get_info(self, obj) -> dict:
        return services.public_info(obj)


class IntegrationWriteSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Integration.Kind.choices)
    name = serializers.CharField(max_length=120)
    config = serializers.DictField(required=False, default=dict)
    secrets = serializers.DictField(required=False, default=dict, write_only=True,
                                    help_text="Write-only: webhook_url, access_token, service_account…")
    events = serializers.MultipleChoiceField(choices=EVENTS, default=["lead.created"])
    bot_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    is_active = serializers.BooleanField(default=True)


class IntegrationUpdateSerializer(IntegrationWriteSerializer):
    kind = serializers.ChoiceField(choices=Integration.Kind.choices, required=False)
    name = serializers.CharField(max_length=120, required=False)


class DeliverySerializer(serializers.ModelSerializer):
    class Meta:
        model = IntegrationDelivery
        fields = ("id", "event", "status", "response_code", "error", "attempts", "created_at")


class GoogleConnectSerializer(serializers.Serializer):
    code = serializers.CharField()
    redirect_uri = serializers.CharField()
    state = serializers.CharField(required=False, allow_blank=True)
    name = serializers.CharField(max_length=120, default="Google Sheets")
    spreadsheet_id = serializers.CharField(max_length=200)
    sheet_name = serializers.CharField(max_length=100, required=False, default="Sheet1")
    events = serializers.MultipleChoiceField(choices=EVENTS, default=["lead.created"])
    bot_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)


class Scoped(WorkspaceScoped):
    write_role = "admin"

    def integration(self) -> Integration:
        item = Integration.objects.filter(workspace=self.request.workspace, pk=self.kwargs["integration_id"]).first()
        if item is None:
            raise AppError("common.not_found", 404)
        return item


class CatalogView(APIView):
    @extend_schema(tags=TAG, summary="Available integrations", responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        from apps.common.i18n import get_request_language

        lang = get_request_language(request)
        return Response({"integrations": [{**item, "description": localized(item["description"], lang)}
                                          for item in CATALOG], "events": list(EVENTS)})


class IntegrationListView(Scoped, generics.ListAPIView):
    serializer_class = IntegrationSerializer

    def get_queryset(self):
        return Integration.objects.filter(workspace=self.request.workspace)

    @extend_schema(tags=TAG, summary="Workspace integrations")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=TAG, summary="Connect an integration", request=IntegrationWriteSerializer,
                   responses={201: IntegrationSerializer})
    def post(self, request):
        require_feature(request.workspace, "integrations")
        serializer = IntegrationWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        config, secrets = services.prepare(data["kind"], data["config"], data["secrets"])
        item = Integration(workspace=request.workspace, kind=data["kind"], name=data["name"], config=config,
                           events=sorted(data["events"]), bot_ids=[str(b) for b in data["bot_ids"]],
                           is_active=data["is_active"], created_by=request.user)
        item.set_secrets(secrets)
        item.save()
        return Response(IntegrationSerializer(item).data, status=status.HTTP_201_CREATED)


class IntegrationDetailView(Scoped, APIView):
    @extend_schema(tags=TAG, summary="Integration details", responses={200: IntegrationSerializer})
    def get(self, request, integration_id):
        return Response(IntegrationSerializer(self.integration()).data)

    @extend_schema(tags=TAG, summary="Update integration", request=IntegrationUpdateSerializer,
                   responses={200: IntegrationSerializer})
    def patch(self, request, integration_id):
        item = self.integration()
        serializer = IntegrationUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        config, secrets = services.prepare(item.kind, {**item.config, **data.get("config", {})},
                                           data.get("secrets", {}), existing=item)
        item.config = config
        item.set_secrets(secrets)
        for key in ("name", "is_active"):
            if key in data:
                setattr(item, key, data[key])
        if "events" in data:
            item.events = sorted(data["events"])
        if "bot_ids" in data:
            item.bot_ids = [str(b) for b in data["bot_ids"]]
        item.save()
        return Response(IntegrationSerializer(item).data)

    @extend_schema(tags=TAG, summary="Delete integration", responses={200: DetailSerializer})
    def delete(self, request, integration_id):
        self.integration().delete()
        return Response({"detail": t("common.deleted", self.lang)})


class IntegrationTestView(Scoped, APIView):
    @extend_schema(tags=TAG, summary="Send a test lead to the integration", request=None,
                   responses={200: DeliverySerializer})
    def post(self, request, integration_id):
        item = self.integration()
        payload = {"bot": {"id": "test", "name": "BotDelus test"}, **services.SAMPLE}
        return Response(DeliverySerializer(services.deliver(item, "lead.created", payload)).data)


class DeliveryListView(Scoped, generics.ListAPIView):
    serializer_class = DeliverySerializer

    def get_queryset(self):
        return IntegrationDelivery.objects.filter(integration=self.integration())

    @extend_schema(tags=TAG, summary="Delivery log")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class GoogleAuthorizeView(Scoped, APIView):
    @extend_schema(tags=TAG, summary="Google Sheets: URL to connect a Google account",
                   parameters=[OpenApiParameter("redirect_uri", str, required=True)], responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            raise AppError("google.not_configured", 503)
        redirect_uri = request.query_params.get("redirect_uri") or settings.GOOGLE_REDIRECT_URI
        state = signing.dumps({"ws": str(request.workspace.pk)}, salt=STATE_SALT)
        params = {"client_id": settings.GOOGLE_CLIENT_ID, "redirect_uri": redirect_uri, "response_type": "code",
                  "scope": connectors.SHEETS_SCOPE, "access_type": "offline", "prompt": "consent", "state": state}
        return Response({"url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}", "state": state})


class GoogleConnectView(Scoped, APIView):
    @extend_schema(tags=TAG, summary="Google Sheets: finish connection with the authorization code",
                   request=GoogleConnectSerializer, responses={201: IntegrationSerializer})
    def post(self, request):
        require_feature(request.workspace, "integrations")
        serializer = GoogleConnectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data.get("state"):
            try:
                signing.loads(data["state"], salt=STATE_SALT, max_age=1800)
            except signing.BadSignature as exc:
                raise AppError("google.invalid_state") from exc
        response = connectors._http().post(connectors.TOKEN_URL, data={
            "code": data["code"], "client_id": settings.GOOGLE_CLIENT_ID, "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "redirect_uri": data["redirect_uri"], "grant_type": "authorization_code"}, timeout=20)
        refresh = response.json().get("refresh_token") if response.status_code == 200 else None
        if not refresh:
            raise AppError("integrations.google_failed")
        item = Integration(workspace=request.workspace, kind="google_sheets", name=data["name"],
                           config={"spreadsheet_id": data["spreadsheet_id"], "sheet_name": data["sheet_name"]},
                           events=sorted(data["events"]), bot_ids=[str(b) for b in data["bot_ids"]],
                           created_by=request.user)
        item.set_secrets({"refresh_token": refresh})
        item.save()
        return Response(IntegrationSerializer(item).data, status=status.HTTP_201_CREATED)
