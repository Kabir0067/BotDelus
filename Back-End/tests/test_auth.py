from unittest import mock

from django.core import mail
from django.test import override_settings

from apps.accounts.google import GoogleProfile
from apps.accounts.models import EmailOTP, User
from apps.workspaces.models import Membership

from .base import PASSWORD, BaseAPITest


class RegistrationTests(BaseAPITest):
    def register(self, email="new@example.com", **extra):
        return self.client.post("/api/v1/auth/register/", {"email": email, "password": PASSWORD,
                                                           "first_name": "Nodir", **extra}, format="json")

    def test_full_registration_flow_with_otp(self):
        response = self.register()
        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(response.data["verification_required"])
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        code = self.last_code()
        self.assertIn(code, message.subject)
        html = message.alternatives[0][0]
        self.assertIn("BotDelus", html)
        self.assertIn(code[0], html)

        blocked = self.client.post("/api/v1/auth/login/", {"email": "new@example.com", "password": PASSWORD})
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.data["error"]["code"], "auth.email_not_verified")
        self.assertTrue(blocked.data["error"]["verification_required"])

        wrong = self.client.post("/api/v1/auth/verify-email/", {"email": "new@example.com", "code": "000000"})
        if code == "000000":  # pragma: no cover - astronomically unlikely
            return
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(wrong.data["error"]["code"], "otp.incorrect")
        self.assertEqual(wrong.data["error"]["attempts_left"], 4)

        ok = self.client.post("/api/v1/auth/verify-email/", {"email": "new@example.com", "code": code})
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertTrue(ok.data["user"]["email_verified"])
        self.assertIn("access", ok.data["tokens"])
        self.assertTrue(ok.data["workspace"]["id"])
        self.assertTrue(any("Welcome" in m.subject for m in mail.outbox))

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {ok.data['tokens']['access']}")
        me = self.client.get("/api/v1/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["email"], "new@example.com")

    def test_russian_registration_email_and_errors(self):
        response = self.register(email="ru@example.com", language="ru")
        self.assertEqual(response.status_code, 201)
        self.assertIn("код", mail.outbox[0].subject)
        self.assertIn("Подтвердите", mail.outbox[0].alternatives[0][0])
        bad = self.client.post("/api/v1/auth/login/", {"email": "nobody@example.com", "password": "x"},
                               HTTP_ACCEPT_LANGUAGE="ru")
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(bad.data["error"]["message"], "Неверная почта или пароль.")

    def test_duplicate_and_weak_password(self):
        self.make_user(email="taken@example.com")
        self.assertEqual(self.register(email="taken@example.com").status_code, 409)
        weak = self.client.post("/api/v1/auth/register/", {"email": "w@example.com", "password": "12345"})
        self.assertEqual(weak.status_code, 400)
        self.assertIn("password", weak.data["error"]["fields"])

    def test_resend_cooldown(self):
        self.register(email="cool@example.com")
        again = self.client.post("/api/v1/auth/resend-code/", {"email": "cool@example.com"})
        self.assertEqual(again.status_code, 429)
        self.assertEqual(again.data["error"]["code"], "otp.cooldown")
        self.assertGreater(again.data["error"]["retry_after"], 0)

    def test_otp_locks_after_max_attempts(self):
        self.register(email="lock@example.com")
        code = self.last_code()
        wrong = "111111" if code != "111111" else "222222"
        for _ in range(5):
            response = self.client.post("/api/v1/auth/verify-email/", {"email": "lock@example.com", "code": wrong})
        self.assertEqual(response.data["error"]["code"], "otp.attempts_exceeded")
        final = self.client.post("/api/v1/auth/verify-email/", {"email": "lock@example.com", "code": code})
        self.assertEqual(final.status_code, 400)

    @override_settings(REQUIRE_EMAIL_VERIFICATION=False)
    def test_registration_without_verification_returns_tokens(self):
        response = self.register(email="fast@example.com")
        self.assertEqual(response.status_code, 201)
        self.assertFalse(response.data["verification_required"])
        self.assertIn("access", response.data["tokens"])


class LoginAndTokenTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()

    def login(self, password=PASSWORD):
        return self.client.post("/api/v1/auth/login/", {"email": "OWNER@example.com", "password": password})

    def test_login_refresh_logout(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        refresh = response.data["tokens"]["refresh"]
        rotated = self.client.post("/api/v1/auth/token/refresh/", {"refresh": refresh})
        self.assertEqual(rotated.status_code, 200)
        self.assertEqual(self.client.post("/api/v1/auth/token/refresh/", {"refresh": refresh}).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {rotated.data['access']}")
        self.assertEqual(self.client.post("/api/v1/auth/logout/", {"refresh": rotated.data["refresh"]}).status_code, 200)
        self.assertEqual(self.client.post("/api/v1/auth/token/refresh/",
                                          {"refresh": rotated.data["refresh"]}).status_code, 401)

    def test_lockout_after_failed_attempts(self):
        for _ in range(5):
            self.assertEqual(self.login("wrong").status_code, 401)
        locked = self.login()
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(locked.data["error"]["code"], "auth.account_locked")

    def test_change_password_revokes_old_tokens(self):
        old = self.login_as(self.user)
        bad = self.client.post("/api/v1/auth/password/change/", {"current_password": "nope", "new_password": "N3w-Secret!x"})
        self.assertEqual(bad.status_code, 400)
        with self.captureOnCommitCallbacks(execute=True):
            ok = self.client.post("/api/v1/auth/password/change/",
                                  {"current_password": PASSWORD, "new_password": "N3w-Secret!x"})
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {ok.data['tokens']['access']}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 200)
        self.assertEqual(self.client.post("/api/v1/auth/token/refresh/", {"refresh": old["refresh"]}).status_code, 401)
        self.assertTrue(any("password" in m.subject.lower() for m in mail.outbox))

    def test_logout_all(self):
        self.login_as(self.user)
        self.assertEqual(self.client.post("/api/v1/auth/logout-all/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)

    def test_profile_update_and_security_events(self):
        self.login_as(self.user)
        response = self.client.patch("/api/v1/auth/me/", {"language": "ru", "timezone": "Europe/Moscow"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["language"], "ru")
        bad = self.client.patch("/api/v1/auth/me/", {"timezone": "Mars/Base"})
        self.assertEqual(bad.status_code, 400)
        self.client.post("/api/v1/auth/login/", {"email": "owner@example.com", "password": PASSWORD})
        events = self.client.get("/api/v1/auth/me/security-events/")
        self.assertEqual(events.status_code, 200)
        self.assertGreaterEqual(events.data["count"], 1)


class PasswordResetTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user(email="reset@example.com")

    def test_two_step_reset(self):
        old = self.login_as(self.user)
        self.client.credentials()
        sent = self.client.post("/api/v1/auth/password/forgot/", {"email": "reset@example.com"})
        self.assertEqual(sent.status_code, 200)
        code = self.last_code()
        verified = self.client.post("/api/v1/auth/password/verify-code/", {"email": "reset@example.com", "code": code})
        self.assertEqual(verified.status_code, 200)
        reset = self.client.post("/api/v1/auth/password/reset/", {
            "email": "reset@example.com", "reset_token": verified.data["reset_token"], "new_password": "Br4nd-New-Pass",
            "new_password_confirm": "Br4nd-New-Pass"})
        self.assertEqual(reset.status_code, 200, reset.content)
        again = self.client.post("/api/v1/auth/password/reset/", {
            "email": "reset@example.com", "reset_token": verified.data["reset_token"], "new_password": "An0ther-Pass!"})
        self.assertEqual(again.status_code, 400)
        login = self.client.post("/api/v1/auth/login/", {"email": "reset@example.com", "password": "Br4nd-New-Pass"})
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old['access']}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)

    def test_one_step_reset_with_code_and_unknown_email(self):
        self.assertEqual(self.client.post("/api/v1/auth/password/forgot/", {"email": "ghost@example.com"}).status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        self.client.post("/api/v1/auth/password/forgot/", {"email": "reset@example.com"})
        code = self.last_code()
        mismatch = self.client.post("/api/v1/auth/password/reset/", {
            "email": "reset@example.com", "code": code, "new_password": "Br4nd-New-Pass", "new_password_confirm": "x"})
        self.assertEqual(mismatch.data["error"]["code"], "auth.passwords_mismatch")
        ok = self.client.post("/api/v1/auth/password/reset/",
                              {"email": "reset@example.com", "code": code, "new_password": "Br4nd-New-Pass"})
        self.assertEqual(ok.status_code, 200)
        self.assertFalse(EmailOTP.objects.filter(email="reset@example.com", consumed_at__isnull=True).exists())

    def test_change_email(self):
        self.login_as(self.user)
        response = self.client.post("/api/v1/auth/me/email/", {"new_email": "fresh@example.com", "password": PASSWORD})
        self.assertEqual(response.status_code, 200, response.content)
        code = self.last_code()
        confirm = self.client.post("/api/v1/auth/me/email/confirm/", {"new_email": "fresh@example.com", "code": code})
        self.assertEqual(confirm.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "fresh@example.com")


@override_settings(GOOGLE_CLIENT_IDS=["test-client.apps.googleusercontent.com"],
                   GOOGLE_CLIENT_ID="test-client.apps.googleusercontent.com")
class GoogleTests(BaseAPITest):
    profile = GoogleProfile(sub="google-123", email="g.user@gmail.com", email_verified=True, given_name="Gulnora",
                            family_name="K", picture="https://lh3.googleusercontent.com/a/x")

    def test_google_sign_up_then_sign_in(self):
        with mock.patch("apps.accounts.google.verify_id_token", return_value=self.profile),                 self.captureOnCommitCallbacks(execute=True):
            first = self.client.post("/api/v1/auth/google/", {"credential": "fake-id-token"})
            second = self.client.post("/api/v1/auth/google/", {"credential": "fake-id-token"})
        self.assertEqual(first.status_code, 200, first.content)
        self.assertTrue(first.data["is_new_user"])
        self.assertFalse(second.data["is_new_user"])
        user = User.objects.get(email="g.user@gmail.com")
        self.assertTrue(user.email_verified)
        self.assertFalse(user.has_usable_password())
        self.assertTrue(Membership.objects.filter(user=user, role="owner").exists())
        login = self.client.post("/api/v1/auth/login/", {"email": "g.user@gmail.com", "password": "whatever"})
        self.assertEqual(login.data["error"]["code"], "auth.use_google")

    def test_google_links_unverified_account_and_drops_password(self):
        squatter = self.make_user(email="g.user@gmail.com", verified=False)
        with mock.patch("apps.accounts.google.verify_id_token", return_value=self.profile):
            response = self.client.post("/api/v1/auth/google/", {"credential": "fake"})
        self.assertEqual(response.status_code, 200)
        squatter.refresh_from_db()
        self.assertEqual(squatter.google_sub, "google-123")
        self.assertFalse(squatter.has_usable_password())

    def test_google_config_and_missing_credential(self):
        config = self.client.get("/api/v1/auth/google/config/")
        self.assertTrue(config.data["enabled"])
        self.assertEqual(self.client.post("/api/v1/auth/google/", {}).data["error"]["code"], "google.missing_credential")
