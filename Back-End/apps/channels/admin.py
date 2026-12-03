from django.contrib import admin

from .models import ChannelConnection


@admin.register(ChannelConnection)
class ChannelConnectionAdmin(admin.ModelAdmin):
    list_display = ("bot", "kind", "display_name", "external_id", "is_active", "last_event_at")
    list_filter = ("kind", "is_active")
    raw_id_fields = ("bot",)
    exclude = ("access_token_encrypted", "app_secret_encrypted")
