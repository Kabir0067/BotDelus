from django.contrib import admin

from .models import Bot, Contact, FAQEntry, KnowledgeSource, Lead


@admin.register(Bot)
class BotAdmin(admin.ModelAdmin):
    list_display = ("name", "workspace", "status", "language", "telegram_username", "web_enabled", "ai_mode",
                    "created_at", "deleted_at")
    list_filter = ("status", "language", "ai_mode", "web_enabled")
    search_fields = ("name", "telegram_username", "workspace__name")
    raw_id_fields = ("workspace", "created_by", "published_version", "ai_credential")
    exclude = ("telegram_token_encrypted", "webhook_secret")


@admin.register(KnowledgeSource)
class KnowledgeSourceAdmin(admin.ModelAdmin):
    list_display = ("title", "bot", "kind", "status", "chunks_count", "created_at")
    list_filter = ("kind", "status")
    raw_id_fields = ("bot", "created_by")


@admin.register(FAQEntry)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("question", "bot", "is_active", "hits")
    raw_id_fields = ("bot",)


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("display_name", "bot", "channel", "messages_count", "last_seen_at")
    list_filter = ("channel", "is_blocked")
    search_fields = ("first_name", "last_name", "username", "external_id", "phone", "email")
    raw_id_fields = ("bot",)


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ("title", "bot", "status", "channel", "created_at")
    list_filter = ("status", "channel")
    raw_id_fields = ("bot", "contact")
