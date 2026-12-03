"""Platform administration API (Django staff only)."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.ai.models import AIModel, AIRequestLog
from apps.billing.models import Plan
from apps.common.exceptions import AppError
from apps.common.i18n import LANGUAGE_CHOICES
from apps.common.permissions import IsStaff
from apps.notifications.models import EmailLog
from apps.wallet.models import TopUpRequest
from apps.workspaces.models import Workspace

TAG = ["Staff"]


class StaffView:
    permission_classes = [permissions.IsAuthenticated, IsStaff]


class StaffUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "language", "email_verified", "is_active", "is_staff",
                  "google_sub", "date_joined", "last_login", "deleted_at")
        read_only_fields = ("id", "email", "google_sub", "date_joined", "last_login", "deleted_at")


class StaffWorkspaceSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email")
    plan = serializers.CharField(source="subscription.plan.code", default=None)
    subscription_status = serializers.CharField(source="subscription.status", default=None)
    bots_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Workspace
        fields = ("id", "name", "slug", "owner_email", "plan", "subscription_status", "bots_count", "is_active",
                  "created_at")


class SetPlanSerializer(serializers.Serializer):
    plan = serializers.SlugField()
    days = serializers.IntegerField(min_value=1, max_value=3650, required=False, allow_null=True)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class AIModelSerializer(serializers.ModelSerializer):
    cooling_down = serializers.SerializerMethodField()

    class Meta:
        model = AIModel
        fields = ("id", "provider", "model_id", "display_name", "context_window", "score", "speed", "is_free",
                  "is_available", "is_enabled", "score_locked", "source", "success_count", "failure_count",
                  "avg_latency_ms", "last_success_at", "last_failure_at", "last_error", "last_synced_at",
                  "cooling_down")
        read_only_fields = ("id", "provider", "model_id", "context_window", "is_free", "source", "success_count",
                            "failure_count", "avg_latency_ms", "last_success_at", "last_failure_at", "last_error",
                            "last_synced_at", "cooling_down")

    def get_cooling_down(self, obj) -> bool:
        from apps.ai.router import model_is_cooling

        return model_is_cooling(obj.provider, obj.model_id)

    def update(self, instance, validated_data):
        if "score" in validated_data:
            validated_data.setdefault("score_locked", True)
        instance = super().update(instance, validated_data)
        from apps.ai.catalog import invalidate_candidates

        invalidate_candidates()
        return instance


class AILogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIRequestLog
        fields = ("id", "feature", "provider", "model_id", "status", "attempts", "prompt_tokens", "completion_tokens",
                  "latency_ms", "error", "trace", "workspace", "user", "bot", "created_at")


class EmailLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailLog
        fields = ("id", "to_email", "subject", "template", "purpose", "language", "status", "provider", "error",
                  "created_at", "sent_at")


class StaffAITestSerializer(serializers.Serializer):
    prompt = serializers.CharField(max_length=4000, default="Say hello in one short sentence.")
    provider = serializers.ChoiceField(choices=["groq", "openrouter", "gemini"], required=False)
    strategy = serializers.ChoiceField(choices=["quality", "fast"], default="quality")


class EmailTestSerializer(serializers.Serializer):
    to = serializers.EmailField()
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default="en")


class StatsView(StaffView, APIView):
    @extend_schema(tags=TAG, summary="Platform statistics", responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        from apps.bots.models import Bot
        from apps.runtime.models import Message

        day = timezone.now() - timedelta(days=1)
        week = timezone.now() - timedelta(days=7)
        ai_day = AIRequestLog.objects.filter(created_at__gte=day)
        return Response({
            "users": {"total": User.objects.filter(deleted_at__isnull=True).count(),
                      "verified": User.objects.filter(email_verified=True, deleted_at__isnull=True).count(),
                      "new_7d": User.objects.filter(date_joined__gte=week).count()},
            "workspaces": Workspace.objects.alive().count(),
            "bots": {"total": Bot.objects.alive().count(),
                     "active": Bot.objects.alive().filter(status=Bot.Status.ACTIVE).count(),
                     "telegram": Bot.objects.alive().filter(telegram_bot_id__isnull=False).count()},
            "messages_24h": Message.objects.filter(created_at__gte=day).count(),
            "ai_24h": {"requests": ai_day.count(), "failed": ai_day.filter(status="failed").count(),
                       "by_provider": list(ai_day.filter(status="success").values("provider")
                                           .annotate(requests=Count("id")).order_by("-requests"))},
            "emails_24h": {"sent": EmailLog.objects.filter(created_at__gte=day, status="sent").count(),
                           "failed": EmailLog.objects.filter(created_at__gte=day, status="failed").count()},
            "config": {"email_provider": settings.EMAIL_PROVIDER, "google_sign_in": bool(settings.GOOGLE_CLIENT_ID),
                       "groq_keys": len(settings.GROQ_API_KEYS), "openrouter_keys": len(settings.OPENROUTER_API_KEYS),
                       "gemini_keys": len(settings.GEMINI_API_KEYS),
                       "telegram_webhook_base": settings.TELEGRAM_WEBHOOK_BASE_URL,
                       "celery_eager": settings.CELERY_TASK_ALWAYS_EAGER},
        })


class UserListView(StaffView, generics.ListAPIView):
    serializer_class = StaffUserSerializer
    search_fields = ["email", "first_name", "last_name"]

    def get_queryset(self):
        return User.objects.all().order_by("-date_joined")

    @extend_schema(tags=TAG, summary="Users")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class UserDetailView(StaffView, generics.UpdateAPIView):
    serializer_class = StaffUserSerializer
    queryset = User.objects.all()
    lookup_url_kwarg = "user_id"
    http_method_names = ["patch"]

    @extend_schema(tags=TAG, summary="Activate / deactivate / make staff")
    def patch(self, request, *args, **kwargs):
        user = self.get_object()
        response = super().partial_update(request, *args, **kwargs)
        if "is_active" in request.data and not user.is_active:
            from apps.accounts.services import revoke_all_sessions

            revoke_all_sessions(user)
        return response


class WorkspaceListView(StaffView, generics.ListAPIView):
    serializer_class = StaffWorkspaceSerializer
    search_fields = ["name", "slug", "owner__email"]

    def get_queryset(self):
        return (Workspace.objects.alive().select_related("owner", "subscription__plan")
                .annotate(bots_count=Count("bots", filter=Q(bots__deleted_at__isnull=True))).order_by("-created_at"))

    @extend_schema(tags=TAG, summary="Workspaces")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class WorkspacePlanView(StaffView, APIView):
    @extend_schema(tags=TAG, summary="Set a workspace plan (after payment)", request=SetPlanSerializer,
                   responses={200: StaffWorkspaceSerializer})
    def post(self, request, workspace_id):
        from apps.billing.services import set_plan

        workspace = Workspace.objects.filter(pk=workspace_id).first()
        if workspace is None:
            raise AppError("common.not_found", 404)
        serializer = SetPlanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not Plan.objects.filter(code=serializer.validated_data["plan"]).exists():
            raise AppError("billing.plan_not_found", field="plan")
        set_plan(workspace, serializer.validated_data["plan"], days=serializer.validated_data.get("days"),
                 note=serializer.validated_data.get("note", ""))
        workspace = (Workspace.objects.select_related("owner", "subscription__plan")
                     .annotate(bots_count=Count("bots")).get(pk=workspace.pk))
        return Response(StaffWorkspaceSerializer(workspace).data)


class AIModelListView(StaffView, generics.ListAPIView):
    serializer_class = AIModelSerializer
    search_fields = ["model_id", "display_name"]
    pagination_class = None

    def get_queryset(self):
        qs = AIModel.objects.all().order_by("-is_enabled", "-is_available", "-score")
        if self.request.query_params.get("provider"):
            qs = qs.filter(provider=self.request.query_params["provider"])
        return qs

    @extend_schema(tags=TAG, summary="AI model catalogue (fallback order = score)",
                   parameters=[OpenApiParameter("provider", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class AIModelDetailView(StaffView, generics.UpdateAPIView):
    serializer_class = AIModelSerializer
    queryset = AIModel.objects.all()
    lookup_url_kwarg = "model_pk"
    http_method_names = ["patch"]

    @extend_schema(tags=TAG, summary="Enable/disable a model or change its priority score")
    def patch(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)


class AIModelSyncView(StaffView, APIView):
    @extend_schema(tags=TAG, summary="Sync free models from Groq, OpenRouter & Gemini now", request=None,
                   responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        from apps.ai.catalog import sync_all

        return Response(sync_all())


class AIHealthView(StaffView, APIView):
    @extend_schema(tags=TAG, summary="AI providers health and fallback order", responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        from apps.ai.router import provider_health, ranked_candidates

        return Response({
            "providers": provider_health(),
            "fallback_order": [{"provider": c.provider, "model": c.model_id, "score": c.score}
                               for c in ranked_candidates()[:50]],
        })


class AITestView(StaffView, APIView):
    @extend_schema(tags=TAG, summary="Run a prompt through the router (shows the fallback trace)",
                   request=StaffAITestSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        from apps.ai.router import AIUnavailableError, router

        serializer = StaffAITestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            result = router.complete([{"role": "user", "content": data["prompt"]}], max_tokens=400,
                                     strategy=data["strategy"],
                                     providers=[data["provider"]] if data.get("provider") else None)
        except AIUnavailableError as exc:
            return Response({"ok": False, "reason": exc.reason, "trace": exc.trace})
        return Response({"ok": True, "text": result.text, "provider": result.provider, "model": result.model,
                         "latency_ms": result.latency_ms, "attempts": result.attempts, "trace": result.trace})


class AILogListView(StaffView, generics.ListAPIView):
    serializer_class = AILogSerializer

    def get_queryset(self):
        qs = AIRequestLog.objects.all()
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    @extend_schema(tags=TAG, summary="AI request log", parameters=[OpenApiParameter("status", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class EmailLogListView(StaffView, generics.ListAPIView):
    serializer_class = EmailLogSerializer
    search_fields = ["to_email", "subject"]

    def get_queryset(self):
        return EmailLog.objects.all()

    @extend_schema(tags=TAG, summary="E-mail delivery log")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class EmailTestView(StaffView, APIView):
    @extend_schema(tags=TAG, summary="Send a test OTP e-mail (checks Gmail settings)", request=EmailTestSerializer,
                   responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        from apps.notifications.services import send_otp_email

        serializer = EmailTestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            log = send_otp_email(email=serializer.validated_data["to"], code="123456", purpose="verify_email",
                                 language=serializer.validated_data["language"], user=request.user, request=request)
        except Exception as exc:  # report the SMTP / API error to the admin
            return Response({"ok": False, "provider": settings.EMAIL_PROVIDER, "error": str(exc)[:500]})
        log.refresh_from_db()
        return Response({"ok": log.status == "sent", "provider": settings.EMAIL_PROVIDER, "status": log.status})


class StaffTopUpSerializer(serializers.ModelSerializer):
    number = serializers.CharField(read_only=True)
    user_email = serializers.EmailField(source="wallet.user.email", read_only=True)
    has_receipt = serializers.SerializerMethodField()
    ai = serializers.SerializerMethodField()

    class Meta:
        model = TopUpRequest
        fields = ("id", "number", "user_email", "amount", "status", "reject_reason", "decided_by", "transaction_ref",
                  "has_receipt", "ai", "created_at", "decided_at")

    def get_has_receipt(self, obj) -> bool:
        return bool(obj.receipt)

    def get_ai(self, obj) -> dict:
        from apps.wallet.receipts import REASON_TEXT

        result = obj.ai_result or {}
        return {"checked": bool(result.get("model")), "reasons": [REASON_TEXT.get(r, r) for r in result.get("reasons") or []]}


REVIEW_ACTION_CHOICES = [("approve", "Approve"), ("reject", "Reject")]


class StaffTopUpReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=REVIEW_ACTION_CHOICES)
    reason = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class WalletTopUpListView(StaffView, generics.ListAPIView):
    serializer_class = StaffTopUpSerializer
    search_fields = ["wallet__user__email", "transaction_ref"]

    def get_queryset(self):
        qs = TopUpRequest.objects.select_related("wallet__user")
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    @extend_schema(tags=TAG, summary="Wallet top-up requests (filter by status=review)",
                   parameters=[OpenApiParameter("status", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class WalletTopUpReceiptView(StaffView, APIView):
    @extend_schema(tags=TAG, summary="Download a wallet top-up receipt",
                   responses={(200, "application/octet-stream"): bytes})
    def get(self, request, topup_id):
        from django.http import FileResponse

        topup = TopUpRequest.objects.filter(pk=topup_id).first()
        if topup is None or not topup.receipt:
            raise AppError("common.not_found", 404)
        ext = topup.receipt.name[topup.receipt.name.rfind("."):] if "." in topup.receipt.name else ".bin"
        return FileResponse(topup.receipt.open("rb"), as_attachment=True, filename=f"{topup.number}{ext}")


class WalletTopUpReviewView(StaffView, APIView):
    @extend_schema(tags=TAG, summary="Approve (credits user wallet) or reject a top-up receipt",
                   request=StaffTopUpReviewSerializer, responses={200: StaffTopUpSerializer})
    def post(self, request, topup_id):
        from apps.wallet import services as wallet_services

        topup = TopUpRequest.objects.select_related("wallet__user").filter(pk=topup_id).first()
        if topup is None:
            raise AppError("common.not_found", 404)
        if topup.status in (TopUpRequest.Status.APPROVED, TopUpRequest.Status.REJECTED):
            raise AppError("payments.invalid_state")
        serializer = StaffTopUpReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        decided_by = f"staff:{request.user.email}"
        if data["action"] == "approve":
            topup = wallet_services.approve_topup(topup, decided_by=decided_by)
        else:
            topup = wallet_services.reject_topup(topup, decided_by=decided_by, reason=data["reason"])
        return Response(StaffTopUpSerializer(topup).data)
