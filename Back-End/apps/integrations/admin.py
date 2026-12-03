from django.contrib import admin

from .models import Integration, IntegrationDelivery


@admin.register(Integration)
class IntegrationAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "workspace", "is_active", "last_status", "last_success_at")
    list_filter = ("kind", "is_active", "last_status")
    exclude = ("secrets_encrypted",)


@admin.register(IntegrationDelivery)
class IntegrationDeliveryAdmin(admin.ModelAdmin):
    list_display = ("integration", "event", "status", "response_code", "attempts", "created_at")
    list_filter = ("status", "event")
    readonly_fields = [f.name for f in IntegrationDelivery._meta.fields]
