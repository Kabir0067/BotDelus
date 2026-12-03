from __future__ import annotations

import logging
import secrets
import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.common.encryption import sha256_hex
from apps.common.exceptions import AppError
from apps.common.permissions import role_at_least
from apps.common.request_info import client_ip

from .models import APIKey, AuditLog, Invitation, Membership, Role, Workspace

logger = logging.getLogger("botdelus.workspaces")
INVITATION_DAYS = 7


def unique_slug(base: str) -> str:
    base = slugify(base or "")[:48] or "workspace"
    slug, n = base, 1
    while Workspace.objects.filter(slug=slug).exists():
        n += 1
        slug = f"{base}-{n}" if n < 50 else f"{base}-{secrets.token_hex(3)}"
    return slug


@transaction.atomic
def create_workspace(owner, name: str, *, language: str | None = None, industry: str = "") -> Workspace:
    workspace = Workspace.objects.create(
        name=name[:120], slug=unique_slug(name), owner=owner,
        language=language or getattr(owner, "language", "en"), timezone=getattr(owner, "timezone", "Asia/Dushanbe"),
        industry=industry,
    )
    Membership.objects.create(workspace=workspace, user=owner, role=Role.OWNER)
    from apps.billing.services import start_subscription

    start_subscription(workspace)
    return workspace


def default_workspace_name(user) -> str:
    language = getattr(user, "language", "en")
    name = user.display_name
    if language == "ru":
        return f"Рабочее пространство {name}"
    if language == "tg":
        return f"Фазои кории {name}"
    return f"{name}'s workspace"


def ensure_personal_workspace(user) -> Workspace:
    membership = (
        Membership.objects.select_related("workspace")
        .filter(user=user, workspace__deleted_at__isnull=True, workspace__is_active=True)
        .order_by("created_at")
        .first()
    )
    if membership:
        return membership.workspace
    return create_workspace(user, default_workspace_name(user))


def resolve_workspace(request) -> tuple[Workspace, str]:
    """Active workspace + caller role, cached on the request."""
    cached = getattr(request, "_bg_workspace", None)
    if cached is not None:
        return cached
    if isinstance(getattr(request, "auth", None), APIKey):
        key = request.auth
        result = (key.workspace, key.role)
    else:
        header = (request.headers.get("X-Workspace-Id") or "").strip()
        base = Membership.objects.select_related("workspace").filter(
            user=request.user, workspace__deleted_at__isnull=True, workspace__is_active=True
        )
        if header:
            try:
                membership = base.filter(workspace_id=uuid.UUID(header)).first()
            except ValueError:
                membership = None
            if membership is None:
                raise AppError("workspace.not_found", 404)
        else:
            membership = base.order_by("created_at").first()
            if membership is None:
                workspace = ensure_personal_workspace(request.user)
                membership = Membership.objects.select_related("workspace").get(workspace=workspace, user=request.user)
        result = (membership.workspace, membership.role)
    request._bg_workspace = result
    request.workspace, request.workspace_role = result
    return result


def audit(workspace, actor, action: str, target=None, request=None, **metadata):
    try:
        AuditLog.objects.create(
            workspace=workspace,
            actor=actor if getattr(actor, "is_authenticated", False) else None,
            action=action[:64],
            target_type=target.__class__.__name__[:40] if target is not None else "",
            target_id=str(getattr(target, "pk", ""))[:64] if target is not None else "",
            metadata=metadata,
            ip=client_ip(request),
        )
    except Exception:  # pragma: no cover
        logger.exception("Audit log failed for %s", action)


# --------------------------------------------------------------------------- members & invitations
def invite(workspace, inviter, *, email: str, role: str, language: str = "en", request=None) -> Invitation:
    email = email.strip().lower()
    if role == Role.OWNER:
        raise AppError("workspace.cannot_invite_owner", field="role")
    if Membership.objects.filter(workspace=workspace, user__email__iexact=email).exists():
        raise AppError("workspace.already_member", 409, field="email")
    from apps.billing.services import check_limit

    check_limit(workspace, "members", Membership.objects.filter(workspace=workspace).count()
                + Invitation.objects.filter(workspace=workspace, status=Invitation.Status.PENDING).count())
    Invitation.objects.filter(workspace=workspace, email=email, status=Invitation.Status.PENDING).update(
        status=Invitation.Status.REVOKED
    )
    try:
        invitation = Invitation.objects.create(
            workspace=workspace, email=email, role=role, invited_by=inviter,
            expires_at=timezone.now() + timedelta(days=INVITATION_DAYS),
        )
    except IntegrityError as exc:  # pragma: no cover - race
        raise AppError("workspace.already_invited", 409) from exc
    from apps.notifications.services import send_invitation_email

    send_invitation_email(invitation, language=language)
    audit(workspace, inviter, "member.invited", invitation, request, email=email, role=role)
    return invitation


@transaction.atomic
def accept_invitation(token: str, user, request=None) -> Membership:
    invitation = Invitation.objects.select_for_update().select_related("workspace").filter(token=token).first()
    if invitation is None or invitation.status != Invitation.Status.PENDING:
        raise AppError("workspace.invitation_invalid", 404)
    if invitation.is_expired:
        invitation.status = Invitation.Status.EXPIRED
        invitation.save(update_fields=["status", "updated_at"])
        raise AppError("workspace.invitation_expired", 410)
    if invitation.email.lower() != user.email.lower():
        raise AppError("workspace.invitation_wrong_email", 403, email=invitation.email)
    membership, _ = Membership.objects.get_or_create(
        workspace=invitation.workspace, user=user,
        defaults={"role": invitation.role, "invited_by": invitation.invited_by},
    )
    invitation.status = Invitation.Status.ACCEPTED
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["status", "accepted_at", "updated_at"])
    audit(invitation.workspace, user, "member.joined", membership, request)
    return membership


def change_member_role(workspace, actor_role: str, membership: Membership, role: str, actor=None, request=None):
    if membership.role == Role.OWNER or role == Role.OWNER:
        raise AppError("workspace.owner_role_locked")
    if not role_at_least(actor_role, "admin") or (membership.role == Role.ADMIN and actor_role != Role.OWNER):
        raise AppError("workspace.insufficient_role", 403, role="owner")
    membership.role = role
    membership.save(update_fields=["role", "updated_at"])
    audit(workspace, actor, "member.role_changed", membership, request, role=role)
    return membership


def remove_member(workspace, actor_role: str, membership: Membership, actor=None, request=None):
    if membership.role == Role.OWNER:
        raise AppError("workspace.owner_cannot_leave")
    is_self = actor is not None and membership.user_id == actor.pk
    if not is_self and (not role_at_least(actor_role, "admin") or
                        (membership.role == Role.ADMIN and actor_role != Role.OWNER)):
        raise AppError("workspace.insufficient_role", 403, role="owner")
    audit(workspace, actor, "member.removed", membership, request, user=str(membership.user_id))
    membership.delete()


@transaction.atomic
def transfer_ownership(workspace, actor, new_owner_membership: Membership, request=None):
    if workspace.owner_id != actor.pk:
        raise AppError("workspace.insufficient_role", 403, role="owner")
    Membership.objects.filter(workspace=workspace, user=actor).update(role=Role.ADMIN)
    new_owner_membership.role = Role.OWNER
    new_owner_membership.save(update_fields=["role", "updated_at"])
    workspace.owner = new_owner_membership.user
    workspace.save(update_fields=["owner", "updated_at"])
    audit(workspace, actor, "workspace.ownership_transferred", workspace, request,
          new_owner=str(new_owner_membership.user_id))


# --------------------------------------------------------------------------- API keys
def create_api_key(workspace, user, *, name: str, role: str = Role.EDITOR, expires_in_days: int | None = None):
    if role == Role.OWNER:
        role = Role.ADMIN
    prefix = secrets.token_hex(6)
    raw = f"bg_{prefix}_{secrets.token_urlsafe(32)}"
    key = APIKey.objects.create(
        workspace=workspace, name=name, prefix=prefix, key_hash=sha256_hex(raw), role=role, created_by=user,
        expires_at=timezone.now() + timedelta(days=expires_in_days) if expires_in_days else None,
    )
    return key, raw
