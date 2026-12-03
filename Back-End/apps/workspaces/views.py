from __future__ import annotations

from django.db.models import Count
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import AppError
from apps.common.i18n import get_request_language
from apps.common.messages import t
from apps.common.permissions import role_at_least
from apps.common.serializers import DetailSerializer

from . import services
from .models import APIKey, AuditLog, Invitation, Membership, Role, Workspace
from .serializers import (
    APIKeyCreatedSerializer, APIKeyCreateSerializer, APIKeySerializer, AuditLogSerializer, InvitationCreateSerializer,
    InvitationPublicSerializer, InvitationSerializer, MemberSerializer, MemberUpdateSerializer,
    TransferOwnershipSerializer, WorkspaceCreateSerializer, WorkspaceSerializer, WorkspaceUpdateSerializer,
)

TAG = ["Workspaces"]


def member_context(request, workspace_id, required: str = "viewer") -> tuple[Workspace, str]:
    membership = (
        Membership.objects.select_related("workspace")
        .filter(user=request.user, workspace_id=workspace_id, workspace__deleted_at__isnull=True,
                workspace__is_active=True)
        .first()
    )
    if membership is None:
        raise AppError("workspace.not_found", 404)
    if not role_at_least(membership.role, required):
        raise AppError("workspace.insufficient_role", 403, role=required)
    return membership.workspace, membership.role


class WorkspaceListCreateView(APIView):
    @extend_schema(tags=TAG, summary="My workspaces", responses={200: WorkspaceSerializer(many=True)})
    def get(self, request):
        memberships = Membership.objects.filter(user=request.user, workspace__deleted_at__isnull=True,
                                                workspace__is_active=True)
        roles = {m.workspace_id: m.role for m in memberships}
        workspaces = Workspace.objects.filter(pk__in=roles).annotate(members_total=Count("memberships")).order_by("created_at")
        return Response(WorkspaceSerializer(workspaces, many=True, context={"request": request, "roles": roles}).data)

    @extend_schema(tags=TAG, summary="Create a workspace", request=WorkspaceCreateSerializer,
                   responses={201: WorkspaceSerializer})
    def post(self, request):
        serializer = WorkspaceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        workspace = services.create_workspace(request.user, **serializer.validated_data)
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data, status=status.HTTP_201_CREATED)


class CurrentWorkspaceView(APIView):
    @extend_schema(tags=TAG, summary="Workspace selected by X-Workspace-Id (or default)",
                   responses={200: WorkspaceSerializer})
    def get(self, request):
        workspace, _ = services.resolve_workspace(request)
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data)


class WorkspaceDetailView(APIView):
    @extend_schema(tags=TAG, summary="Workspace details", responses={200: WorkspaceSerializer})
    def get(self, request, workspace_id):
        workspace, _ = member_context(request, workspace_id)
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data)

    @extend_schema(tags=TAG, summary="Update workspace", request=WorkspaceUpdateSerializer,
                   responses={200: WorkspaceSerializer})
    def patch(self, request, workspace_id):
        workspace, _ = member_context(request, workspace_id, "admin")
        serializer = WorkspaceUpdateSerializer(workspace, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        services.audit(workspace, request.user, "workspace.updated", workspace, request, fields=list(request.data))
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data)

    @extend_schema(tags=TAG, summary="Delete workspace (owner only)", responses={200: DetailSerializer})
    def delete(self, request, workspace_id):
        workspace, _ = member_context(request, workspace_id, "owner")
        if Membership.objects.filter(user=request.user, workspace__deleted_at__isnull=True).count() <= 1:
            raise AppError("workspace.last_workspace")
        workspace.is_active = False
        workspace.deleted_at = timezone.now()
        workspace.save(update_fields=["is_active", "deleted_at", "updated_at"])
        return Response({"detail": t("common.deleted", get_request_language(request))})


class MemberListView(APIView):
    @extend_schema(tags=TAG, summary="Workspace members", responses={200: MemberSerializer(many=True)})
    def get(self, request, workspace_id):
        workspace, _ = member_context(request, workspace_id)
        members = Membership.objects.select_related("user").filter(workspace=workspace)
        return Response(MemberSerializer(members, many=True).data)


class MemberDetailView(APIView):
    def _get(self, request, workspace_id, membership_id):
        workspace, role = member_context(request, workspace_id)
        membership = Membership.objects.select_related("user").filter(workspace=workspace, pk=membership_id).first()
        if membership is None:
            raise AppError("common.not_found", 404)
        return workspace, role, membership

    @extend_schema(tags=TAG, summary="Change member role", request=MemberUpdateSerializer,
                   responses={200: MemberSerializer})
    def patch(self, request, workspace_id, membership_id):
        workspace, role, membership = self._get(request, workspace_id, membership_id)
        serializer = MemberUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.change_member_role(workspace, role, membership, serializer.validated_data["role"], request.user, request)
        return Response(MemberSerializer(membership).data)

    @extend_schema(tags=TAG, summary="Remove member (or leave the workspace)", responses={200: DetailSerializer})
    def delete(self, request, workspace_id, membership_id):
        workspace, role, membership = self._get(request, workspace_id, membership_id)
        services.remove_member(workspace, role, membership, request.user, request)
        return Response({"detail": t("common.deleted", get_request_language(request))})


class TransferOwnershipView(APIView):
    @extend_schema(tags=TAG, summary="Transfer ownership to another member", request=TransferOwnershipSerializer,
                   responses={200: WorkspaceSerializer})
    def post(self, request, workspace_id):
        workspace, _ = member_context(request, workspace_id, "owner")
        serializer = TransferOwnershipSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = Membership.objects.filter(workspace=workspace, pk=serializer.validated_data["membership_id"]).first()
        if membership is None:
            raise AppError("common.not_found", 404)
        services.transfer_ownership(workspace, request.user, membership, request)
        return Response(WorkspaceSerializer(workspace, context={"request": request}).data)


class InvitationListCreateView(APIView):
    @extend_schema(tags=TAG, summary="Pending and past invitations", responses={200: InvitationSerializer(many=True)})
    def get(self, request, workspace_id):
        workspace, _ = member_context(request, workspace_id, "admin")
        return Response(InvitationSerializer(Invitation.objects.filter(workspace=workspace), many=True).data)

    @extend_schema(tags=TAG, summary="Invite a teammate by e-mail", request=InvitationCreateSerializer,
                   responses={201: InvitationSerializer})
    def post(self, request, workspace_id):
        workspace, _ = member_context(request, workspace_id, "admin")
        serializer = InvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = services.invite(workspace, request.user, language=get_request_language(request), request=request,
                                     **serializer.validated_data)
        return Response(InvitationSerializer(invitation).data, status=status.HTTP_201_CREATED)


class InvitationRevokeView(APIView):
    @extend_schema(tags=TAG, summary="Revoke an invitation", responses={200: DetailSerializer})
    def delete(self, request, workspace_id, invitation_id):
        workspace, _ = member_context(request, workspace_id, "admin")
        Invitation.objects.filter(workspace=workspace, pk=invitation_id, status=Invitation.Status.PENDING).update(
            status=Invitation.Status.REVOKED
        )
        return Response({"detail": t("common.deleted", get_request_language(request))})


class InvitationPublicView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(tags=TAG, summary="Invitation preview (public)", responses={200: InvitationPublicSerializer})
    def get(self, request, token):
        invitation = Invitation.objects.select_related("workspace", "invited_by").filter(token=token).first()
        if invitation is None:
            raise AppError("workspace.invitation_invalid", 404)
        return Response({
            "email": invitation.email, "role": invitation.role,
            "status": Invitation.Status.EXPIRED if invitation.status == "pending" and invitation.is_expired else invitation.status,
            "workspace_name": invitation.workspace.name,
            "invited_by": invitation.invited_by.display_name if invitation.invited_by else None,
            "expires_at": invitation.expires_at,
        })


class InvitationAcceptView(APIView):
    @extend_schema(tags=TAG, summary="Accept an invitation", request=None, responses={200: WorkspaceSerializer})
    def post(self, request, token):
        membership = services.accept_invitation(token, request.user, request)
        return Response(WorkspaceSerializer(membership.workspace, context={"request": request}).data)


class APIKeyListCreateView(APIView):
    @extend_schema(tags=TAG, summary="Workspace API keys", responses={200: APIKeySerializer(many=True)})
    def get(self, request, workspace_id):
        workspace, _ = member_context(request, workspace_id, "admin")
        return Response(APIKeySerializer(APIKey.objects.filter(workspace=workspace), many=True).data)

    @extend_schema(tags=TAG, summary="Create an API key (shown once)", request=APIKeyCreateSerializer,
                   responses={201: APIKeyCreatedSerializer})
    def post(self, request, workspace_id):
        workspace, _ = member_context(request, workspace_id, "admin")
        from apps.billing.services import require_feature

        require_feature(workspace, "api_access")
        serializer = APIKeyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        key, raw = services.create_api_key(workspace, request.user, **serializer.validated_data)
        services.audit(workspace, request.user, "api_key.created", key, request)
        data = APIKeySerializer(key).data
        data["key"] = raw
        return Response(data, status=status.HTTP_201_CREATED)


class APIKeyRevokeView(APIView):
    @extend_schema(tags=TAG, summary="Revoke an API key", responses={200: DetailSerializer})
    def delete(self, request, workspace_id, key_id):
        workspace, _ = member_context(request, workspace_id, "admin")
        APIKey.objects.filter(workspace=workspace, pk=key_id, revoked_at__isnull=True).update(revoked_at=timezone.now())
        services.audit(workspace, request.user, "api_key.revoked", None, request, key=str(key_id))
        return Response({"detail": t("common.deleted", get_request_language(request))})


class AuditLogView(generics.ListAPIView):
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        workspace, _ = member_context(self.request, self.kwargs["workspace_id"], "admin")
        return AuditLog.objects.select_related("actor").filter(workspace=workspace)

    @extend_schema(tags=TAG, summary="Audit log")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


__all__ = ["Role"]
