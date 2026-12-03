from django.contrib import admin, messages

from .models import AgentSession, AICredential, AIModel, AIRequestLog, AssistantMessage, AssistantThread, IdeaSession


@admin.register(AIModel)
class AIModelAdmin(admin.ModelAdmin):
    list_display = ("model_id", "provider", "score", "speed", "is_enabled", "is_available", "success_count",
                    "failure_count", "avg_latency_ms", "last_success_at")
    list_filter = ("provider", "is_enabled", "is_available", "source")
    list_editable = ("score", "is_enabled")
    search_fields = ("model_id", "display_name")
    actions = ["sync_now"]

    @admin.action(description="Sync model catalogue from Groq & OpenRouter")
    def sync_now(self, request, queryset):
        from .catalog import sync_all

        self.message_user(request, f"Sync result: {sync_all()}", messages.SUCCESS)


@admin.register(AIRequestLog)
class AIRequestLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "feature", "provider", "model_id", "status", "attempts", "latency_ms")
    list_filter = ("status", "provider", "feature")
    search_fields = ("model_id", "error")
    readonly_fields = [f.name for f in AIRequestLog._meta.fields]


@admin.register(AICredential)
class AICredentialAdmin(admin.ModelAdmin):
    list_display = ("name", "provider", "workspace", "is_active", "last_test_ok")
    exclude = ("api_key_encrypted",)


class AssistantMessageInline(admin.TabularInline):
    model = AssistantMessage
    extra = 0
    fields = ("role", "content", "is_fallback", "feedback")
    readonly_fields = fields


@admin.register(AssistantThread)
class AssistantThreadAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "mode", "language", "message_count", "last_message_at")
    list_filter = ("mode", "language")
    inlines = [AssistantMessageInline]


@admin.register(IdeaSession)
class IdeaSessionAdmin(admin.ModelAdmin):
    list_display = ("user", "language", "source", "created_at")


@admin.register(AgentSession)
class AgentSessionAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "workspace", "bot", "language", "updated_at")
    list_filter = ("language", "is_archived")
    search_fields = ("title", "user__email")
    raw_id_fields = ("user", "workspace", "bot")
    readonly_fields = ("state",)
