from django.contrib import admin, messages

from . import services
from .models import TopUpRequest, Wallet, WalletTransaction


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ("user", "balance", "coins", "referral_code", "referred_by", "created_at")
    search_fields = ("user__email", "referral_code")
    raw_id_fields = ("user", "referred_by")
    readonly_fields = ("balance", "coins")  # balances change only through the ledger


@admin.register(WalletTransaction)
class WalletTransactionAdmin(admin.ModelAdmin):
    list_display = ("wallet", "kind", "unit", "amount", "balance_after", "description", "created_at")
    list_filter = ("kind", "unit")
    search_fields = ("wallet__user__email", "description")


@admin.register(TopUpRequest)
class TopUpAdmin(admin.ModelAdmin):
    list_display = ("number", "wallet", "amount", "status", "decided_by", "created_at")
    list_filter = ("status",)
    search_fields = ("wallet__user__email", "transaction_ref")
    readonly_fields = ("ai_result", "receipt_hash", "transaction_ref", "decided_by", "decided_at")
    actions = ["approve", "reject"]

    @admin.action(description="✅ Approve and credit the balance")
    def approve(self, request, queryset):
        for topup in queryset.filter(status=TopUpRequest.Status.REVIEW):
            services.approve_topup(topup, decided_by=f"staff:{request.user.email}")
        self.message_user(request, "Approved", messages.SUCCESS)

    @admin.action(description="❌ Reject")
    def reject(self, request, queryset):
        for topup in queryset.filter(status=TopUpRequest.Status.REVIEW):
            services.reject_topup(topup, decided_by=f"staff:{request.user.email}", reason="Rejected by support")
        self.message_user(request, "Rejected", messages.WARNING)
