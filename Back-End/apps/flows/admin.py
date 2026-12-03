from django.contrib import admin

from .models import Flow, FlowVersion


@admin.register(Flow)
class FlowAdmin(admin.ModelAdmin):
    list_display = ("bot", "revision", "updated_by", "updated_at")
    raw_id_fields = ("bot", "updated_by")


@admin.register(FlowVersion)
class FlowVersionAdmin(admin.ModelAdmin):
    list_display = ("bot", "number", "note", "published_by", "created_at")
    raw_id_fields = ("bot", "published_by")
