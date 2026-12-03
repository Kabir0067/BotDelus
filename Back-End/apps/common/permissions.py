from __future__ import annotations

from rest_framework.permissions import SAFE_METHODS, BasePermission

from .exceptions import AppError

ROLE_RANK = {"viewer": 1, "editor": 2, "admin": 3, "owner": 4}


def role_at_least(role: str | None, required: str) -> bool:
    return ROLE_RANK.get(role or "", 0) >= ROLE_RANK[required]


class WorkspacePermission(BasePermission):
    """Resolve the active workspace (X-Workspace-Id) and enforce the member role.

    Views may set `read_role` (default viewer) and `write_role` (default editor).
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        from apps.workspaces.services import resolve_workspace

        _, role = resolve_workspace(request)
        required = (
            getattr(view, "read_role", "viewer")
            if request.method in SAFE_METHODS
            else getattr(view, "write_role", "editor")
        )
        if not role_at_least(role, required):
            raise AppError("workspace.insufficient_role", 403, role=required)
        return True


class IsStaff(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)
