from __future__ import annotations

from django.conf import settings
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import AppError
from apps.common.i18n import get_request_language
from apps.common.messages import t
from apps.common.serializers import DetailSerializer, ErrorSerializer
from apps.common.throttles import AuthThrottle, OTPThrottle

from . import google, services
from .models import AuthEvent, EmailOTP
from .otp import otp_meta
from .serializers import (
    AuthEventSerializer, AuthResponseSerializer, ChangeEmailSerializer, ChangePasswordSerializer,
    ConfirmChangeEmailSerializer, DeleteAccountSerializer, ForgotPasswordSerializer, GoogleAuthorizeUrlSerializer,
    GoogleAuthSerializer, GoogleConfigSerializer, LoginSerializer, OTPSentSerializer, ProfileUpdateSerializer,
    RefreshSerializer, RegisterResponseSerializer, RegisterSerializer, ResendCodeSerializer, ResetPasswordSerializer,
    ResetTokenSerializer, TokenPairSerializer, TokensResponseSerializer, UserSerializer, VerifyEmailSerializer,
    VerifyResetCodeSerializer,
)

ERRORS = {400: ErrorSerializer, 401: ErrorSerializer, 429: ErrorSerializer}


def _auth_response(payload: dict, code=status.HTTP_200_OK) -> Response:
    return Response(AuthResponseSerializer(payload).data, status=code)


class PublicAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []
    throttle_classes = [AuthThrottle]

    @property
    def lang(self) -> str:
        return get_request_language(self.request)

    def validated(self, serializer_class):
        serializer = serializer_class(data=self.request.data, context={"request": self.request})
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


# --------------------------------------------------------------------------- registration
class RegisterView(PublicAPIView):
    @extend_schema(
        tags=["Auth"], summary="Register with e-mail and password", request=RegisterSerializer,
        responses={201: RegisterResponseSerializer, 409: ErrorSerializer, **ERRORS},
        description="Creates the account and e-mails a 6-digit verification code (Gmail). "
                    "Then call `verify-email`. If `REQUIRE_EMAIL_VERIFICATION=false`, tokens are returned at once.",
        examples=[OpenApiExample("Register", value={"email": "alex@example.com", "password": "Str0ng-Passw0rd",
                                                    "first_name": "Alex", "language": "en"}, request_only=True)],
    )
    def post(self, request):
        data = self.validated(RegisterSerializer)
        language = data.get("language") or self.lang
        user, verification_sent = services.register(
            email=data["email"], password=data["password"], first_name=data.get("first_name", ""),
            last_name=data.get("last_name", ""), language=language,
            marketing_opt_in=data.get("marketing_opt_in", False), request=request, referral_code=data.get("ref", ""),
        )
        body = {
            "detail": t("auth.registered_check_email" if verification_sent else "auth.registered", language),
            "verification_required": verification_sent,
            "user": UserSerializer(user).data,
            "tokens": None,
            **otp_meta(user.email, EmailOTP.Purpose.VERIFY_EMAIL),
        }
        if not verification_sent:
            body["tokens"] = services.auth_payload(user, is_new_user=True)["tokens"]
        return Response(body, status=status.HTTP_201_CREATED)


class VerifyEmailView(PublicAPIView):
    throttle_classes = [OTPThrottle]

    @extend_schema(tags=["Auth"], summary="Confirm e-mail with the OTP code", request=VerifyEmailSerializer,
                   responses={200: AuthResponseSerializer, **ERRORS},
                   description="Activates the account and logs the user in (returns JWT tokens).")
    def post(self, request):
        data = self.validated(VerifyEmailSerializer)
        user = services.verify_email(email=data["email"], code=data["code"], request=request)
        return _auth_response(services.auth_payload(user, is_new_user=True))


class ResendCodeView(PublicAPIView):
    throttle_classes = [OTPThrottle]

    @extend_schema(tags=["Auth"], summary="Resend an OTP code", request=ResendCodeSerializer,
                   responses={200: OTPSentSerializer, **ERRORS},
                   description="`purpose`: `verify_email` or `reset_password`. Respects a resend cooldown.")
    def post(self, request):
        data = self.validated(ResendCodeSerializer)
        meta = services.resend_code(email=data["email"], purpose=data["purpose"], request=request, language=self.lang)
        return Response({"detail": t("otp.sent", self.lang), **meta})


# --------------------------------------------------------------------------- login / tokens
class LoginView(PublicAPIView):
    @extend_schema(tags=["Auth"], summary="Log in with e-mail and password", request=LoginSerializer,
                   responses={200: AuthResponseSerializer, 403: ErrorSerializer, **ERRORS},
                   description="Locked for a while after several wrong passwords. Unverified accounts get "
                               "`auth.email_not_verified` (403) and a fresh code is e-mailed automatically.")
    def post(self, request):
        data = self.validated(LoginSerializer)
        user = services.login(email=data["email"], password=data["password"], request=request, language=self.lang)
        return _auth_response(services.auth_payload(user))


class GoogleAuthView(PublicAPIView):
    @extend_schema(
        tags=["Auth"], summary="Sign in / sign up with Google", request=GoogleAuthSerializer,
        responses={200: AuthResponseSerializer, 409: ErrorSerializer, 503: ErrorSerializer, **ERRORS},
        description="Send **one** of: `credential` (GIS ID token), `code` (+ `redirect_uri`), or `access_token`. "
                    "New users are created automatically; existing e-mail accounts are linked.",
    )
    def post(self, request):
        data = self.validated(GoogleAuthSerializer)
        if data.get("state") and not google.check_state(data["state"]):
            raise AppError("google.invalid_state")
        if data.get("credential"):
            profile = google.verify_id_token(data["credential"])
        elif data.get("code"):
            profile = google.exchange_code(data["code"], data.get("redirect_uri"))
        else:
            profile = google.verify_access_token(data["access_token"])
        user, created = services.google_login(profile, language=data.get("language") or self.lang, request=request,
                                              referral_code=data.get("ref", ""))
        return _auth_response(services.auth_payload(user, is_new_user=created))


class GoogleConfigView(PublicAPIView):
    throttle_classes: list = []

    @extend_schema(tags=["Auth"], summary="Google Sign-In configuration for the frontend",
                   responses={200: GoogleConfigSerializer})
    def get(self, request):
        return Response({
            "enabled": google.is_configured(),
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "code_flow_enabled": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
        })


class GoogleAuthorizeUrlView(PublicAPIView):
    @extend_schema(tags=["Auth"], summary="Build a Google OAuth redirect URL (code flow)",
                   parameters=[OpenApiParameter("redirect_uri", str, required=False)],
                   responses={200: GoogleAuthorizeUrlSerializer, 503: ErrorSerializer})
    def get(self, request):
        return Response(google.authorization_url(request.query_params.get("redirect_uri"), self.lang))


class RefreshView(PublicAPIView):
    @extend_schema(tags=["Auth"], summary="Refresh JWT tokens (rotation)", request=RefreshSerializer,
                   responses={200: TokenPairSerializer, 401: ErrorSerializer})
    def post(self, request):
        data = self.validated(RefreshSerializer)
        return Response(services.refresh_tokens(data["refresh"]))


class LogoutView(APIView):
    @extend_schema(tags=["Auth"], summary="Log out (revoke this refresh token)", request=RefreshSerializer,
                   responses={200: DetailSerializer})
    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.logout(serializer.validated_data["refresh"], user=request.user, request=request)
        return Response({"detail": t("auth.logged_out", get_request_language(request))})


class LogoutAllView(APIView):
    @extend_schema(tags=["Auth"], summary="Log out from all devices", request=None, responses={200: DetailSerializer})
    def post(self, request):
        services.logout_all(request.user, request=request)
        return Response({"detail": t("auth.logged_out_all", get_request_language(request))})


# --------------------------------------------------------------------------- passwords
class ForgotPasswordView(PublicAPIView):
    throttle_classes = [OTPThrottle]

    @extend_schema(tags=["Auth"], summary="Forgot password — e-mail a reset code", request=ForgotPasswordSerializer,
                   responses={200: OTPSentSerializer, 429: ErrorSerializer},
                   description="Always answers the same way so attackers cannot discover registered e-mails.")
    def post(self, request):
        data = self.validated(ForgotPasswordSerializer)
        meta = services.forgot_password(email=data["email"], request=request, language=self.lang)
        return Response({"detail": t("auth.reset_code_sent", self.lang), **meta})


class VerifyResetCodeView(PublicAPIView):
    throttle_classes = [OTPThrottle]

    @extend_schema(tags=["Auth"], summary="Check the reset code → short-lived reset token",
                   request=VerifyResetCodeSerializer, responses={200: ResetTokenSerializer, **ERRORS},
                   description="Two-step UX: verify the code first, then send `reset_token` to `password/reset/`.")
    def post(self, request):
        data = self.validated(VerifyResetCodeSerializer)
        token = services.verify_reset_code(email=data["email"], code=data["code"])
        return Response({"reset_token": token, "expires_in": settings.PASSWORD_RESET_TOKEN_MINUTES * 60})


class ResetPasswordView(PublicAPIView):
    throttle_classes = [OTPThrottle]

    @extend_schema(tags=["Auth"], summary="Set a new password (with code or reset token)",
                   request=ResetPasswordSerializer, responses={200: AuthResponseSerializer, **ERRORS},
                   description="Signs out every other device and logs the user in with fresh tokens.")
    def post(self, request):
        data = self.validated(ResetPasswordSerializer)
        user = services.reset_password(
            email=data["email"], new_password=data["new_password"], code=data.get("code", ""),
            reset_token=data.get("reset_token", ""), request=request,
        )
        return _auth_response(services.auth_payload(user))


class ChangePasswordView(APIView):
    @extend_schema(tags=["Auth"], summary="Change (or set) password", request=ChangePasswordSerializer,
                   responses={200: TokensResponseSerializer, **ERRORS},
                   description="Other sessions are revoked; the response contains new tokens for this device.")
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tokens = services.change_password(
            request.user, current_password=serializer.validated_data.get("current_password", ""),
            new_password=serializer.validated_data["new_password"], request=request,
        )
        return Response({"detail": t("auth.password_changed", get_request_language(request)), "tokens": tokens})


# --------------------------------------------------------------------------- profile
class MeView(generics.RetrieveUpdateAPIView):
    http_method_names = ["get", "patch", "delete"]

    def get_object(self):
        return self.request.user

    def get_serializer_class(self):
        return ProfileUpdateSerializer if self.request.method == "PATCH" else UserSerializer

    @extend_schema(tags=["Account"], summary="Current user profile", responses={200: UserSerializer})
    def get(self, request, *args, **kwargs):
        return Response(UserSerializer(request.user).data)

    @extend_schema(tags=["Account"], summary="Update profile / language", request=ProfileUpdateSerializer,
                   responses={200: UserSerializer})
    def patch(self, request, *args, **kwargs):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)

    @extend_schema(tags=["Account"], summary="Delete my account", request=DeleteAccountSerializer,
                   responses={200: DetailSerializer, 400: ErrorSerializer})
    def delete(self, request, *args, **kwargs):
        serializer = DeleteAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not serializer.validated_data["confirm"]:
            raise AppError("auth.confirm_required", field="confirm")
        lang = get_request_language(request)
        services.delete_account(request.user, password=serializer.validated_data.get("password", ""), request=request)
        return Response({"detail": t("auth.account_deleted", lang)})


class ChangeEmailView(APIView):
    throttle_classes = [OTPThrottle]

    @extend_schema(tags=["Account"], summary="Request e-mail change (code sent to the new address)",
                   request=ChangeEmailSerializer, responses={200: OTPSentSerializer, **ERRORS})
    def post(self, request):
        serializer = ChangeEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lang = get_request_language(request)
        meta = services.request_email_change(request.user, request=request, language=lang, **serializer.validated_data)
        return Response({"detail": t("otp.sent", lang), **meta})


class ConfirmChangeEmailView(APIView):
    throttle_classes = [OTPThrottle]

    @extend_schema(tags=["Account"], summary="Confirm e-mail change", request=ConfirmChangeEmailSerializer,
                   responses={200: TokensResponseSerializer, **ERRORS})
    def post(self, request):
        serializer = ConfirmChangeEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tokens = services.confirm_email_change(request.user, request=request, **serializer.validated_data)
        return Response({"detail": t("auth.email_changed", get_request_language(request)), "tokens": tokens})


class SecurityEventsView(generics.ListAPIView):
    serializer_class = AuthEventSerializer

    def get_queryset(self):
        return AuthEvent.objects.filter(user=self.request.user)

    @extend_schema(tags=["Account"], summary="My security journal (logins, password changes…)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class DemoView(PublicAPIView):
    """One-click demo account full of sample data — perfect for presentations."""

    def get_throttles(self):
        return [] if self.request.method == "GET" else super().get_throttles()

    @extend_schema(tags=["Auth"], summary="Is the one-click demo available?", responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        return Response({"enabled": settings.DEMO_MODE_ENABLED})

    @extend_schema(tags=["Auth"], summary="🎬 Open a demo account with live sample data (bots, chats, leads, analytics)",
                   request=None, responses={201: AuthResponseSerializer})
    def post(self, request):
        from apps.common.i18n import get_request_language, normalize_language

        from . import demo

        if not settings.DEMO_MODE_ENABLED:
            raise AppError("demo.disabled", 404)
        user = demo.create_demo_account(normalize_language(get_request_language(request)))
        return _auth_response(services.auth_payload(user, is_new_user=False), status.HTTP_201_CREATED)
