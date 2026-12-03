from django.contrib import admin

from .models import DailyStat


@admin.register(DailyStat)
class DailyStatAdmin(admin.ModelAdmin):
    list_display = ("bot", "date", "messages_in", "messages_out", "ai_replies", "new_contacts", "leads")
    list_filter = ("date",)
    raw_id_fields = ("bot", "workspace")
