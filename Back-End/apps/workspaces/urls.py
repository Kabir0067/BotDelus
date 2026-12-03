from django.urls import path

from . import views

urlpatterns = [
    path("workspaces/", views.WorkspaceListCreateView.as_view(), name="workspaces"),
    path("workspaces/current/", views.CurrentWorkspaceView.as_view(), name="workspace-current"),
    path("workspaces/<uuid:workspace_id>/", views.WorkspaceDetailView.as_view(), name="workspace-detail"),
    path("workspaces/<uuid:workspace_id>/members/", views.MemberListView.as_view(), name="workspace-members"),
    path("workspaces/<uuid:workspace_id>/members/<uuid:membership_id>/", views.MemberDetailView.as_view(),
         name="workspace-member"),
    path("workspaces/<uuid:workspace_id>/transfer-ownership/", views.TransferOwnershipView.as_view(),
         name="workspace-transfer"),
    path("workspaces/<uuid:workspace_id>/invitations/", views.InvitationListCreateView.as_view(),
         name="workspace-invitations"),
    path("workspaces/<uuid:workspace_id>/invitations/<uuid:invitation_id>/", views.InvitationRevokeView.as_view(),
         name="workspace-invitation"),
    path("workspaces/<uuid:workspace_id>/api-keys/", views.APIKeyListCreateView.as_view(), name="workspace-api-keys"),
    path("workspaces/<uuid:workspace_id>/api-keys/<uuid:key_id>/", views.APIKeyRevokeView.as_view(),
         name="workspace-api-key"),
    path("workspaces/<uuid:workspace_id>/audit-logs/", views.AuditLogView.as_view(), name="workspace-audit"),
    path("invitations/<str:token>/", views.InvitationPublicView.as_view(), name="invitation-public"),
    path("invitations/<str:token>/accept/", views.InvitationAcceptView.as_view(), name="invitation-accept"),
]
