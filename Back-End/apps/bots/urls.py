from django.urls import path

from . import views

B = "bots/<uuid:bot_id>/"

urlpatterns = [
    path("bots/", views.BotListCreateView.as_view(), name="bots"),
    path("bots/magic/", views.BotMagicView.as_view(), name="bots-magic"),
    path("bots/from-template/", views.BotFromTemplateView.as_view(), name="bots-from-template"),
    path("bots/telegram/verify-token/", views.TelegramVerifyView.as_view(), name="bots-telegram-verify"),
    path(B, views.BotDetailView.as_view(), name="bot-detail"),
    path(B + "duplicate/", views.BotDuplicateView.as_view(), name="bot-duplicate"),
    path(B + "pause/", views.BotPauseView.as_view(), name="bot-pause"),
    path(B + "resume/", views.BotResumeView.as_view(), name="bot-resume"),
    path(B + "telegram/", views.BotTelegramView.as_view(), name="bot-telegram"),
    path(B + "telegram/profile/", views.BotTelegramProfileView.as_view(), name="bot-telegram-profile"),
    path(B + "telegram/refresh-webhook/", views.BotWebhookRefreshView.as_view(), name="bot-telegram-webhook"),
    path(B + "ai/test/", views.BotAITestView.as_view(), name="bot-ai-test"),
    path(B + "knowledge/", views.KnowledgeListView.as_view(), name="bot-knowledge"),
    path(B + "knowledge/text/", views.KnowledgeTextView.as_view(), name="bot-knowledge-text"),
    path(B + "knowledge/url/", views.KnowledgeURLView.as_view(), name="bot-knowledge-url"),
    path(B + "knowledge/file/", views.KnowledgeFileView.as_view(), name="bot-knowledge-file"),
    path(B + "knowledge/search/", views.KnowledgeSearchView.as_view(), name="bot-knowledge-search"),
    path(B + "knowledge/<uuid:source_id>/", views.KnowledgeDetailView.as_view(), name="bot-knowledge-detail"),
    path(B + "knowledge/<uuid:source_id>/reindex/", views.KnowledgeReindexView.as_view(), name="bot-knowledge-reindex"),
    path(B + "faq/", views.FAQListCreateView.as_view(), name="bot-faq"),
    path(B + "faq/bulk/", views.FAQBulkView.as_view(), name="bot-faq-bulk"),
    path(B + "faq/<uuid:faq_id>/", views.FAQDetailView.as_view(), name="bot-faq-detail"),
    path(B + "contacts/", views.ContactListView.as_view(), name="bot-contacts"),
    path(B + "contacts/<uuid:contact_id>/", views.ContactDetailView.as_view(), name="bot-contact-detail"),
    path(B + "leads/", views.LeadListView.as_view(), name="bot-leads"),
    path(B + "leads/<uuid:lead_id>/", views.LeadDetailView.as_view(), name="bot-lead-detail"),
    path(B + "export/", views.ExportView.as_view(), name="bot-export"),
]
