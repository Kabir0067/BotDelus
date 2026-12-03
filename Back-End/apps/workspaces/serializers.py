from rest_framework import serializers

from apps.accounts.serializers import UserSerializer
from apps.common.i18n import LANGUAGE_CHOICES

from .models import ASSIGNABLE_ROLE_CHOICES, APIKey, AuditLog, Invitation, Membership, Role, Workspace


class WorkspaceSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    members_count = serializers.SerializerMethodField()
    plan = serializers.SerializerMethodField()

    class Meta:
        model = Workspace
        fields = ("id", "name", "slug", "language", "timezone", "logo_url", "industry", "role", "members_count",
                  "plan", "owner", "created_at", "updated_at")
        read_only_fields = ("id", "slug", "role", "members_count", "plan", "owner", "created_at", "updated_at")

    def get_role(self, obj) -> str | None:
        roles = self.context.get("roles") or {}
        if obj.pk in roles:
            return roles[obj.pk]
        request = self.context.get("request")
        if request is None:
            return None
        return Membership.objects.filter(workspace=obj, user=request.user).values_list("role", flat=True).first()

    def get_members_count(self, obj) -> int:
        return getattr(obj, "members_total", None) or obj.memberships.count()

    def get_plan(self, obj) -> str | None:
        sub = getattr(obj, "subscription", None)
        return sub.plan.code if sub and sub.plan_id else None


class WorkspaceCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)
    industry = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")


class WorkspaceUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ("name", "language", "timezone", "logo_url", "industry")


class MemberSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = ("id", "user", "role", "created_at")


class MemberUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLE_CHOICES)


class TransferOwnershipSerializer(serializers.Serializer):
    membership_id = serializers.UUIDField()


class InvitationSerializer(serializers.ModelSerializer):
    invited_by_email = serializers.EmailField(source="invited_by.email", read_only=True, default=None)

    class Meta:
        model = Invitation
        fields = ("id", "email", "role", "status", "expires_at", "accepted_at", "invited_by_email", "created_at")
        read_only_fields = fields


class InvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLE_CHOICES, default=Role.EDITOR)


class InvitationPublicSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.CharField()
    status = serializers.CharField()
    workspace_name = serializers.CharField()
    invited_by = serializers.CharField(allow_null=True)
    expires_at = serializers.DateTimeField()


class APIKeySerializer(serializers.ModelSerializer):
    is_active = serializers.BooleanField(read_only=True)
    preview = serializers.SerializerMethodField()

    class Meta:
        model = APIKey
        fields = ("id", "name", "preview", "role", "is_active", "last_used_at", "expires_at", "revoked_at", "created_at")
        read_only_fields = fields

    def get_preview(self, obj) -> str:
        return f"bg_{obj.prefix}_••••••••"


class APIKeyCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80)
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLE_CHOICES, default=Role.EDITOR)
    expires_in_days = serializers.IntegerField(required=False, min_value=1, max_value=3650, allow_null=True)


class APIKeyCreatedSerializer(APIKeySerializer):
    key = serializers.CharField(help_text="Shown only once — store it safely.")

    class Meta(APIKeySerializer.Meta):
        fields = APIKeySerializer.Meta.fields + ("key",)


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = ("id", "action", "actor_email", "target_type", "target_id", "metadata", "ip", "created_at")
