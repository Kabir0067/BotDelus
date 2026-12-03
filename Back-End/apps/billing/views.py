from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.i18n import get_request_language, localized
from apps.common.messages import t
from apps.common.permissions import WorkspacePermission
from apps.common.serializers import DetailSerializer

from . import services
from .models import Plan
from .plans import FEATURE_LABELS


class PlanSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    features = serializers.SerializerMethodField()

    class Meta:
        model = Plan
        fields = ("code", "name", "description", "price_monthly", "currency", "max_bots", "max_messages_month",
                  "max_ai_requests_month", "max_knowledge_sources", "max_members", "features")

    def _lang(self):
        return get_request_language(self.context.get("request"))

    def get_name(self, obj) -> str:
        return localized(obj.name, self._lang())

    def get_description(self, obj) -> str:
        return localized(obj.description, self._lang())

    def get_features(self, obj) -> list[dict]:
        lang = self._lang()
        return [{"code": f, "label": localized(FEATURE_LABELS.get(f, {"en": f}), lang)} for f in obj.features]


class UsageItemSerializer(serializers.Serializer):
    used = serializers.IntegerField(allow_null=True)
    limit = serializers.IntegerField()


class UsageSerializer(serializers.Serializer):
    bots = UsageItemSerializer()
    members = UsageItemSerializer()
    messages = UsageItemSerializer()
    ai_requests = UsageItemSerializer()
    knowledge_sources_per_bot = UsageItemSerializer()
    period = serializers.CharField()


class SubscriptionSerializer(serializers.Serializer):
    plan = PlanSerializer()
    status = serializers.CharField()
    trial_ends_at = serializers.DateTimeField(allow_null=True)
    current_period_end = serializers.DateTimeField(allow_null=True)
    usage = UsageSerializer()


class UpgradeRequestSerializer(serializers.Serializer):
    plan = serializers.SlugField()
    message = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class PlanListView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []

    @extend_schema(tags=["Billing"], summary="Public pricing plans", responses={200: PlanSerializer(many=True)})
    def get(self, request):
        plans = Plan.objects.filter(is_public=True)
        return Response(PlanSerializer(plans, many=True, context={"request": request}).data)


class SubscriptionView(APIView):
    permission_classes = [permissions.IsAuthenticated, WorkspacePermission]

    @extend_schema(tags=["Billing"], summary="Current plan, trial and usage", responses={200: SubscriptionSerializer})
    def get(self, request):
        sub = services.get_subscription(request.workspace)
        data = {
            "plan": PlanSerializer(sub.plan, context={"request": request}).data,
            "status": sub.status,
            "trial_ends_at": sub.trial_ends_at,
            "current_period_end": sub.current_period_end,
            "usage": services.usage_summary(request.workspace),
        }
        return Response(data)


class UpgradeRequestView(APIView):
    permission_classes = [permissions.IsAuthenticated, WorkspacePermission]
    write_role = "admin"

    @extend_schema(tags=["Billing"], summary="Request a plan upgrade (our team contacts you)",
                   request=UpgradeRequestSerializer, responses={200: DetailSerializer})
    def post(self, request):
        serializer = UpgradeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        from django.core.mail import mail_admins, send_mail

        body = (f"Workspace: {request.workspace.name} ({request.workspace.pk})\nUser: {request.user.email}\n"
                f"Plan: {serializer.validated_data['plan']}\n\n{serializer.validated_data.get('message', '')}")
        try:
            send_mail(f"[BotDelus] Upgrade request: {serializer.validated_data['plan']}", body,
                      settings.DEFAULT_FROM_EMAIL, [settings.SUPPORT_EMAIL], fail_silently=True)
        except Exception:  # pragma: no cover
            mail_admins("Upgrade request", body, fail_silently=True)
        return Response({"detail": t("billing.upgrade_requested", get_request_language(request))})
