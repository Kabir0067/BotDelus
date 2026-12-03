from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class BotDelusJWTAuthentication(JWTAuthentication):
    """JWT auth that also rejects tokens issued before a password change / global logout."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if user.deleted_at is not None or not user.is_active:
            raise AuthenticationFailed("User is inactive", code="user_inactive")
        if int(validated_token.get("ver", 0)) != user.token_version:
            raise AuthenticationFailed("Token has been revoked", code="token_revoked")
        return user
