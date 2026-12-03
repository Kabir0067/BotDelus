from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="auth-register"),
    path("verify-email/", views.VerifyEmailView.as_view(), name="auth-verify-email"),
    path("resend-code/", views.ResendCodeView.as_view(), name="auth-resend-code"),
    path("login/", views.LoginView.as_view(), name="auth-login"),
    path("google/", views.GoogleAuthView.as_view(), name="auth-google"),
    path("google/config/", views.GoogleConfigView.as_view(), name="auth-google-config"),
    path("demo/", views.DemoView.as_view(), name="auth-demo"),
    path("google/authorize-url/", views.GoogleAuthorizeUrlView.as_view(), name="auth-google-authorize-url"),
    path("token/refresh/", views.RefreshView.as_view(), name="auth-token-refresh"),
    path("logout/", views.LogoutView.as_view(), name="auth-logout"),
    path("logout-all/", views.LogoutAllView.as_view(), name="auth-logout-all"),
    path("password/forgot/", views.ForgotPasswordView.as_view(), name="auth-password-forgot"),
    path("password/verify-code/", views.VerifyResetCodeView.as_view(), name="auth-password-verify-code"),
    path("password/reset/", views.ResetPasswordView.as_view(), name="auth-password-reset"),
    path("password/change/", views.ChangePasswordView.as_view(), name="auth-password-change"),
    path("me/", views.MeView.as_view(), name="auth-me"),
    path("me/email/", views.ChangeEmailView.as_view(), name="auth-me-email"),
    path("me/email/confirm/", views.ConfirmChangeEmailView.as_view(), name="auth-me-email-confirm"),
    path("me/security-events/", views.SecurityEventsView.as_view(), name="auth-me-security-events"),
]
