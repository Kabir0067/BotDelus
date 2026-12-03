from django.contrib import admin

from .models import BotEvent, Broadcast, Conversation, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    fields = ("direction", "sender", "text", "ai_generated", "created_at")
    readonly_fields = fields
    can_delete = False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("bot", "contact", "channel", "status", "needs_human", "message_count", "last_message_at")
    list_filter = ("channel", "status", "needs_human", "is_test")
    raw_id_fields = ("bot", "contact", "flow_version", "assigned_to")
    inlines = [MessageInline]


@admin.register(Broadcast)
class BroadcastAdmin(admin.ModelAdmin):
    list_display = ("bot", "status", "total", "sent", "failed", "created_at")
    list_filter = ("status",)
    raw_id_fields = ("bot", "created_by")


@admin.register(BotEvent)
class BotEventAdmin(admin.ModelAdmin):
    list_display = ("bot", "level", "code", "message", "created_at")
    list_filter = ("level", "code")
    raw_id_fields = ("bot",)
