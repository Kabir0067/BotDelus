from django.contrib import admin

from .models import EmailLog, Notification


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = ("to_email", "template", "status", "provider", "language", "created_at", "sent_at")
    list_filter = ("status", "template", "provider")
    search_fields = ("to_email", "subject")
    readonly_fields = [f.name for f in EmailLog._meta.fields]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "kind", "read_at", "created_at")
    list_filter = ("kind",)
