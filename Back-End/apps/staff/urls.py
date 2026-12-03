from django.urls import path

from . import views

urlpatterns = [
    path("stats/", views.StatsView.as_view(), name="staff-stats"),
    path("users/", views.UserListView.as_view(), name="staff-users"),
    path("users/<uuid:user_id>/", views.UserDetailView.as_view(), name="staff-user"),
    path("workspaces/", views.WorkspaceListView.as_view(), name="staff-workspaces"),
    path("workspaces/<uuid:workspace_id>/plan/", views.WorkspacePlanView.as_view(), name="staff-workspace-plan"),
    path("ai/models/", views.AIModelListView.as_view(), name="staff-ai-models"),
    path("ai/models/sync/", views.AIModelSyncView.as_view(), name="staff-ai-models-sync"),
    path("ai/models/<uuid:model_pk>/", views.AIModelDetailView.as_view(), name="staff-ai-model"),
    path("ai/health/", views.AIHealthView.as_view(), name="staff-ai-health"),
    path("ai/test/", views.AITestView.as_view(), name="staff-ai-test"),
    path("ai/logs/", views.AILogListView.as_view(), name="staff-ai-logs"),
    path("emails/", views.EmailLogListView.as_view(), name="staff-emails"),
    path("emails/test/", views.EmailTestView.as_view(), name="staff-emails-test"),
    path("wallet/topups/", views.WalletTopUpListView.as_view(), name="staff-wallet-topups"),
    path("wallet/topups/<uuid:topup_id>/receipt/", views.WalletTopUpReceiptView.as_view(),
         name="staff-wallet-topup-receipt"),
    path("wallet/topups/<uuid:topup_id>/review/", views.WalletTopUpReviewView.as_view(),
         name="staff-wallet-topup-review"),
]
