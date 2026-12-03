"""Wallet API: balances, ledger, coin conversion, referral link and receipt top-ups (+ Telegram review webhook)."""
from __future__ import annotations

import json

from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.i18n import get_request_language, normalize_language

from . import services, telegram_review
from .models import TopUpRequest, Wallet, WalletTransaction

TAG = ["Wallet"]


class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTransaction
        fields = ("id", "kind", "unit", "amount", "balance_after", "description", "created_at")


class TopUpSerializer(serializers.ModelSerializer):
    number = serializers.CharField(read_only=True)
    ai = serializers.SerializerMethodField()

    class Meta:
        model = TopUpRequest
        fields = ("id", "number", "amount", "status", "reject_reason", "decided_by", "ai", "created_at", "decided_at")

    def get_ai(self, obj) -> dict:
        from .receipts import REASON_TEXT

        result = obj.ai_result or {}
        return {"checked": bool(result.get("model")), "reasons": [REASON_TEXT.get(r, r) for r in result.get("reasons") or []]}


class TopUpCreateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    receipt = serializers.FileField()


class ConvertSerializer(serializers.Serializer):
    coins = serializers.IntegerField(min_value=1)


def wallet_payload(wallet: Wallet, language: str) -> dict:
    invited = wallet.invitees.count()
    earned = sum(int(t.amount) for t in wallet.transactions.filter(kind=WalletTransaction.Kind.REFERRAL))
    return {
        "balance": str(services.money(wallet.balance)), "coins": wallet.coins, "currency": settings.WALLET_CURRENCY,
        "coins_per_unit": settings.WALLET_COINS_PER_UNIT, "coins_value": str(services.money(wallet.coins / settings.WALLET_COINS_PER_UNIT)),
        "min_convert_coins": settings.WALLET_MIN_CONVERT_COINS,
        "topup": {"min": settings.WALLET_TOPUP_MIN, "max": settings.WALLET_TOPUP_MAX,
                  "details": services.payment_details(language), "ai_check": settings.WALLET_AI_AUTO_APPROVE},
        "referral": {"code": wallet.referral_code, "link": services.referral_link(wallet), "invited": invited,
                     "coins_earned": earned, "reward_coins": settings.REFERRAL_REWARD_COINS,
                     "welcome_coins": settings.REFERRAL_WELCOME_COINS},
    }


class WalletView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(tags=TAG, summary="My wallet: money balance, coins, referral link and top-up details",
                   responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        wallet = services.get_wallet(request.user)
        return Response(wallet_payload(wallet, normalize_language(get_request_language(request))))


class TransactionListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = TransactionSerializer

    def get_queryset(self):
        return WalletTransaction.objects.filter(wallet__user=self.request.user)

    @extend_schema(tags=TAG, summary="Wallet history (money and coins)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class ConvertView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(tags=TAG, summary="Convert coins to money balance", request=ConvertSerializer,
                   responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = ConvertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(services.convert_coins(request.user, serializer.validated_data["coins"]))


class TopUpListCreateView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = TopUpSerializer
    parser_classes = [MultiPartParser, FormParser]

    def get_queryset(self):
        return TopUpRequest.objects.filter(wallet__user=self.request.user)

    @extend_schema(tags=TAG, summary="My top-up requests")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=TAG, summary="💳 Top up: upload the payment receipt (AI checks it, a manager confirms doubtful ones)",
                   request={"multipart/form-data": TopUpCreateSerializer}, responses={201: TopUpSerializer})
    def post(self, request):
        serializer = TopUpCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        topup = services.create_topup(request.user, amount=serializer.validated_data["amount"],
                                      upload=serializer.validated_data["receipt"])
        topup.refresh_from_db()
        return Response(TopUpSerializer(topup).data, status=status.HTTP_201_CREATED)


@csrf_exempt
def telegram_review_webhook(request, secret: str):
    """Updates from the managers' review bot (Accept / Decline buttons and decline reasons)."""
    if request.method != "POST":
        return HttpResponse(status=405)
    if not telegram_review.configured() or secret != telegram_review.webhook_secret():
        return HttpResponseForbidden()
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token", "") != telegram_review.webhook_secret():
        return HttpResponseForbidden()
    try:
        telegram_review.handle_update(json.loads(request.body or b"{}"))
    except Exception:  # Telegram retries on errors — never loop on one bad update
        import logging

        logging.getLogger("botdelus.wallet").exception("Wallet review update failed")
    return JsonResponse({"ok": True})
