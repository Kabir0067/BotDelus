from __future__ import annotations

import json

from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import AppError
from apps.common.i18n import get_request_language
from apps.common.messages import t
from apps.common.permissions import IsStaff, WorkspacePermission

from . import payments
from .models import Invoice


class InvoiceSerializer(serializers.ModelSerializer):
    plan = serializers.CharField(source="plan.code")
    has_receipt = serializers.SerializerMethodField()
    workspace_name = serializers.CharField(source="workspace.name", read_only=True)

    class Meta:
        model = Invoice
        fields = ("id", "number", "plan", "months", "amount", "currency", "provider", "status", "checkout_url",
                  "has_receipt", "receipt_uploaded_at", "review_note", "paid_at", "workspace_name", "created_at")

    def get_has_receipt(self, obj) -> bool:
        return bool(obj.receipt)


class CheckoutSerializer(serializers.Serializer):
    plan = serializers.SlugField()
    months = serializers.ChoiceField(choices=[1, 3, 6, 12], default=1)
    provider = serializers.ChoiceField(choices=Invoice.Provider.choices, default=Invoice.Provider.MANUAL)


class ReceiptSerializer(serializers.Serializer):
    receipt = serializers.FileField()


class ReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["approve", "reject"])
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class PaymentMethodsSerializer(serializers.Serializer):
    currency = serializers.CharField()
    manual = serializers.DictField()
    stripe = serializers.DictField()
    discounts = serializers.DictField()


class WorkspaceBilling:
    permission_classes = [permissions.IsAuthenticated, WorkspacePermission]
    write_role = "admin"
    read_role = "admin"

    def invoice(self) -> Invoice:
        invoice = Invoice.objects.select_related("plan", "workspace").filter(
            workspace=self.request.workspace, pk=self.kwargs["invoice_id"]).first()
        if invoice is None:
            raise AppError("common.not_found", 404)
        return invoice


class PaymentMethodsView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(tags=["Billing"], summary="How a plan can be paid", responses={200: PaymentMethodsSerializer})
    def get(self, request):
        lang = get_request_language(request)
        enabled = payments.providers()
        return Response({
            "currency": settings.BILLING_CURRENCY,
            "manual": {"enabled": enabled["manual"],
                       "instructions": {"ru": settings.PAYMENT_MANUAL_DETAILS_RU,
                                        "tg": settings.PAYMENT_MANUAL_DETAILS_TG}.get(lang, settings.PAYMENT_MANUAL_DETAILS_EN)},
            "stripe": {"enabled": enabled["stripe"]},
            "discounts": {str(k): int(v * 100) for k, v in payments.DISCOUNTS.items()},
        })


class CheckoutView(WorkspaceBilling, APIView):
    @extend_schema(tags=["Billing"], summary="💳 Buy / extend a plan (creates an invoice)", request=CheckoutSerializer,
                   responses={201: InvoiceSerializer},
                   description="`manual` → pay by transfer and upload the receipt; `stripe` → open `checkout_url`.")
    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        invoice = payments.create_invoice(request.workspace, request.user, plan_code=data["plan"],
                                          months=int(data["months"]), provider=data["provider"])
        return Response(InvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED)


class InvoiceListView(WorkspaceBilling, generics.ListAPIView):
    serializer_class = InvoiceSerializer

    def get_queryset(self):
        return Invoice.objects.select_related("plan", "workspace").filter(workspace=self.request.workspace)

    @extend_schema(tags=["Billing"], summary="My invoices")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class InvoiceDetailView(WorkspaceBilling, APIView):
    @extend_schema(tags=["Billing"], summary="Invoice details", responses={200: InvoiceSerializer})
    def get(self, request, invoice_id):
        return Response(InvoiceSerializer(self.invoice()).data)


class InvoiceReceiptView(WorkspaceBilling, APIView):
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(tags=["Billing"], summary="Upload the payment receipt (JPG, PNG, PDF)",
                   request={"multipart/form-data": ReceiptSerializer}, responses={200: InvoiceSerializer})
    def post(self, request, invoice_id):
        serializer = ReceiptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = payments.upload_receipt(self.invoice(), serializer.validated_data["receipt"])
        return Response(InvoiceSerializer(invoice).data)


class InvoiceCancelView(WorkspaceBilling, APIView):
    @extend_schema(tags=["Billing"], summary="Cancel an unpaid invoice", request=None, responses={200: InvoiceSerializer})
    def post(self, request, invoice_id):
        invoice = self.invoice()
        if invoice.status not in (Invoice.Status.PENDING, Invoice.Status.REJECTED):
            raise AppError("payments.invalid_state")
        invoice.status = Invoice.Status.CANCELED
        invoice.save(update_fields=["status", "updated_at"])
        return Response(InvoiceSerializer(invoice).data)


# --------------------------------------------------------------------------- staff
class StaffInvoiceListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsStaff]
    serializer_class = InvoiceSerializer
    search_fields = ["number", "workspace__name"]

    def get_queryset(self):
        qs = Invoice.objects.select_related("plan", "workspace")
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    @extend_schema(tags=["Staff"], summary="Invoices (filter by status=under_review)",
                   parameters=[OpenApiParameter("status", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class StaffInvoiceReviewView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStaff]

    @extend_schema(tags=["Staff"], summary="Approve (activates the plan) or reject a payment", request=ReviewSerializer,
                   responses={200: InvoiceSerializer})
    def post(self, request, invoice_id):
        invoice = Invoice.objects.select_related("plan", "workspace").filter(pk=invoice_id).first()
        if invoice is None:
            raise AppError("common.not_found", 404)
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["action"] == "approve":
            invoice = payments.mark_paid(invoice, reviewer=request.user, note=data["note"])
        else:
            invoice = payments.reject(invoice, reviewer=request.user, note=data["note"])
        return Response(InvoiceSerializer(invoice).data)


class StaffInvoiceReceiptView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsStaff]

    @extend_schema(tags=["Staff"], summary="Download the uploaded receipt", responses={(200, "application/octet-stream"): bytes})
    def get(self, request, invoice_id):
        invoice = Invoice.objects.filter(pk=invoice_id).first()
        if invoice is None or not invoice.receipt:
            raise AppError("common.not_found", 404)
        return FileResponse(invoice.receipt.open("rb"), as_attachment=True,
                            filename=f"{invoice.number}{invoice.receipt.name[invoice.receipt.name.rfind('.'):]}")


@csrf_exempt
@require_POST
def stripe_webhook(request):
    if not payments.verify_stripe_signature(request.body, request.headers.get("Stripe-Signature", ""),
                                            settings.STRIPE_WEBHOOK_SECRET):
        return JsonResponse({"ok": False}, status=400)
    try:
        event = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"ok": False}, status=400)
    return JsonResponse({"ok": True, "handled": payments.handle_stripe_event(event)})


__all__ = ["t"]
