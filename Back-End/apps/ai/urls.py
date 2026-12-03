from django.urls import path

from . import agent_views, views

urlpatterns = [
    path("ai/status/", views.StatusView.as_view(), name="ai-status"),
    path("ai/agent/sessions/", agent_views.AgentSessionListView.as_view(), name="ai-agent-sessions"),
    path("ai/agent/sessions/<uuid:session_id>/", agent_views.AgentSessionDetailView.as_view(), name="ai-agent-session"),
    path("ai/agent/sessions/<uuid:session_id>/messages/", agent_views.AgentMessageView.as_view(),
         name="ai-agent-messages"),
    path("ai/assistant/threads/", views.ThreadListCreateView.as_view(), name="ai-threads"),
    path("ai/assistant/threads/<uuid:thread_id>/", views.ThreadDetailView.as_view(), name="ai-thread"),
    path("ai/assistant/threads/<uuid:thread_id>/messages/", views.ThreadMessagesView.as_view(), name="ai-thread-messages"),
    path("ai/assistant/ask/", views.AskView.as_view(), name="ai-ask"),
    path("ai/assistant/messages/<uuid:message_id>/feedback/", views.MessageFeedbackView.as_view(), name="ai-feedback"),
    path("ai/assistant/suggestions/", views.SuggestionsView.as_view(), name="ai-suggestions"),
    path("ai/ideas/", views.IdeaListCreateView.as_view(), name="ai-ideas"),
    path("ai/ideas/inspiration/", views.InspirationView.as_view(), name="ai-ideas-inspiration"),
    path("ai/ideas/<uuid:idea_id>/", views.IdeaDetailView.as_view(), name="ai-idea"),
    path("ai/ideas/<uuid:idea_id>/build/", views.IdeaBuildView.as_view(), name="ai-idea-build"),
    path("ai/tools/text/", views.TextToolView.as_view(), name="ai-tools-text"),
    path("ai/tools/faq/", views.FAQToolView.as_view(), name="ai-tools-faq"),
    path("ai/tools/system-prompt/", views.SystemPromptToolView.as_view(), name="ai-tools-system-prompt"),
    path("ai/providers/", views.ProviderListView.as_view(), name="ai-providers"),
    path("ai/credentials/", views.CredentialListCreateView.as_view(), name="ai-credentials"),
    path("ai/credentials/<uuid:credential_id>/", views.CredentialDetailView.as_view(), name="ai-credential"),
    path("ai/credentials/<uuid:credential_id>/test/", views.CredentialTestView.as_view(), name="ai-credential-test"),
    path("ai/credentials/<uuid:credential_id>/models/", views.CredentialModelsView.as_view(), name="ai-credential-models"),
]
