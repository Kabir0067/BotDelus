from __future__ import annotations

import zoneinfo
from functools import lru_cache

from rest_framework import serializers

from apps.common.i18n import LANGUAGE_CHOICES
from apps.common.serializers import LangMixin

from .models import AuthEvent, EmailOTP, User


@lru_cache(maxsize=1)
def _timezones() -> frozenset:
    return frozenset(zoneinfo.available_timezones())


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    has_password = serializers.SerializerMethodField()
    google_connected = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id", "email", "first_name", "last_name", "full_name", "avatar_url", "language", "timezone",
            "email_verified", "has_password", "google_connected", "is_staff", "onboarding_completed",
            "marketing_opt_in", "date_joined", "last_login",
        )
        read_only_fields = fields

    def get_has_password(self, obj) -> bool:
        return obj.has_usable_password()

    def get_google_connected(self, obj) -> bool:
        return bool(obj.google_sub)


class ProfileUpdateSerializer(LangMixin, serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "avatar_url", "language", "timezone", "onboarding_completed",
                  "marketing_opt_in")

    def validate_timezone(self, value):
        if value not in _timezones():
            raise serializers.ValidationError("Unknown time zone." if self.lang == "en" else "Неизвестный часовой пояс.")
        return value


class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    token_type = serializers.CharField(default="Bearer")
    access_expires_in = serializers.IntegerField(help_text="Seconds")
    refresh_expires_in = serializers.IntegerField(help_text="Seconds")


class WorkspaceBriefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    slug = serializers.CharField()


class AuthResponseSerializer(serializers.Serializer):
    user = UserSerializer()
    tokens = TokenPairSerializer()
    workspace = WorkspaceBriefSerializer()
    is_new_user = serializers.BooleanField()


class OTPSentSerializer(serializers.Serializer):
    detail = serializers.CharField()
    email = serializers.EmailField()
    expires_in = serializers.IntegerField(help_text="Code lifetime in seconds")
    resend_in = serializers.IntegerField(help_text="Seconds until a new code can be requested")
    code_length = serializers.IntegerField()


class RegisterResponseSerializer(OTPSentSerializer):
    verification_required = serializers.BooleanField()
    user = UserSerializer()
    tokens = TokenPairSerializer(required=False, allow_null=True)


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, max_length=128, style={"input_type": "password"})
    password_confirm = serializers.CharField(write_only=True, max_length=128, required=False)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)
    marketing_opt_in = serializers.BooleanField(required=False, default=False)
    ref = serializers.CharField(max_length=16, required=False, allow_blank=True, default="",
                                help_text="Referral code from an invitation link (?ref=CODE)")

    def validate(self, attrs):
        confirm = attrs.pop("password_confirm", None)
        if confirm is not None and confirm != attrs["password"]:
            from apps.common.exceptions import AppError

            raise AppError("auth.passwords_mismatch", field="password_confirm")
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})


class VerifyEmailSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=12)


class ResendCodeSerializer(serializers.Serializer):
    email = serializers.EmailField()
    purpose = serializers.ChoiceField(
        choices=[EmailOTP.Purpose.VERIFY_EMAIL, EmailOTP.Purpose.RESET_PASSWORD],
        default=EmailOTP.Purpose.VERIFY_EMAIL,
    )


class GoogleAuthSerializer(serializers.Serializer):
    credential = serializers.CharField(required=False, help_text="ID token from the Google Identity Services button")
    code = serializers.CharField(required=False, help_text="Authorization code (redirect or popup `auth-code` flow)")
    access_token = serializers.CharField(required=False, help_text="Access token (implicit `useGoogleLogin` flow)")
    redirect_uri = serializers.CharField(required=False, help_text="Redirect URI used for the code ('postmessage' for popups)")
    state = serializers.CharField(required=False)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)
    ref = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if not any(attrs.get(k) for k in ("credential", "code", "access_token")):
            from apps.common.exceptions import AppError

            raise AppError("google.missing_credential", field="credential")
        return attrs


class GoogleConfigSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    client_id = serializers.CharField(allow_blank=True)
    redirect_uri = serializers.CharField()
    code_flow_enabled = serializers.BooleanField()


class GoogleAuthorizeUrlSerializer(serializers.Serializer):
    url = serializers.URLField()
    state = serializers.CharField()
    redirect_uri = serializers.CharField()


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class VerifyResetCodeSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=12)


class ResetTokenSerializer(serializers.Serializer):
    reset_token = serializers.CharField()
    expires_in = serializers.IntegerField()


class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=12, required=False, allow_blank=True)
    reset_token = serializers.CharField(required=False, allow_blank=True)
    new_password = serializers.CharField(write_only=True, max_length=128)
    new_password_confirm = serializers.CharField(write_only=True, max_length=128, required=False)

    def validate(self, attrs):
        from apps.common.exceptions import AppError

        if not attrs.get("code") and not attrs.get("reset_token"):
            raise AppError("auth.reset_token_invalid", field="code")
        confirm = attrs.get("new_password_confirm")
        if confirm is not None and confirm != attrs["new_password"]:
            raise AppError("auth.passwords_mismatch", field="new_password_confirm")
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, required=False, allow_blank=True,
                                             help_text="Not required if the account has no password yet (Google sign-up)")
    new_password = serializers.CharField(write_only=True, max_length=128)
    new_password_confirm = serializers.CharField(write_only=True, max_length=128, required=False)

    def validate(self, attrs):
        confirm = attrs.get("new_password_confirm")
        if confirm is not None and confirm != attrs["new_password"]:
            from apps.common.exceptions import AppError

            raise AppError("auth.passwords_mismatch", field="new_password_confirm")
        return attrs


class TokensResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()
    tokens = TokenPairSerializer()


class ChangeEmailSerializer(serializers.Serializer):
    new_email = serializers.EmailField()
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)


class ConfirmChangeEmailSerializer(serializers.Serializer):
    new_email = serializers.EmailField()
    code = serializers.CharField(max_length=12)


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    confirm = serializers.BooleanField(help_text="Must be true")


class AuthEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuthEvent
        fields = ("id", "event", "success", "ip", "user_agent", "created_at")
