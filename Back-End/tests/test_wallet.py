"""Wallet: two balances, referral coins, coin exchange, AI-checked receipts with a Telegram review group."""
import json
from decimal import Decimal
from unittest import mock

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.wallet import telegram_review
from apps.wallet.models import TopUpRequest, Wallet, WalletTransaction
from apps.wallet.services import get_wallet

from .base import BaseAPITest, chat_response

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
AI = {"GEMINI_API_KEYS": ["AIza-test"], "GROQ_API_KEYS": [], "OPENROUTER_API_KEYS": [],
      "WALLET_RECIPIENT_MATCH": ["4417"], "WALLET_TELEGRAM_BOT_TOKEN": "123:review",
      "WALLET_TELEGRAM_CHAT_ID": "-1001", "WALLET_TELEGRAM_ADMIN_IDS": []}


def receipt_json(amount="150.00", txn="TX-1", **extra):
    return json.dumps({"is_receipt": True, "successful": True, "amount": amount, "currency": "TJS",
                       "recipient": "BotDelus **** 4417", "datetime": timezone.localtime().strftime("%Y-%m-%d %H:%M"),
                       "transaction_id": txn, "edited_signs": False, "confidence": 0.95, **extra})


class FakeTelegram:
    def __init__(self):
        self.calls = []
        self.next_id = 500

    def __call__(self, method, data=None, files=None, timeout=30):
        self.calls.append((method, data or {}))
        self.next_id += 1
        return {"message_id": self.next_id} if method.startswith("send") else True


class WalletTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()
        self.login_as(self.user)

    def upload(self, amount="150.00", content=PNG, name="receipt.png"):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post("/api/v1/wallet/topups/", {"amount": amount, "receipt": SimpleUploadedFile(
                name, content, content_type="image/png")}, format="multipart")

    def test_wallet_overview_and_coin_exchange(self):
        data = self.client.get("/api/v1/wallet/").data
        self.assertEqual((data["balance"], data["coins"], data["currency"]), ("0.00", 0, "TJS"))
        self.assertIn(f"ref={data['referral']['code']}", data["referral"]["link"])
        wallet = get_wallet(self.user)
        Wallet.objects.filter(pk=wallet.pk).update(coins=250)
        self.assertEqual(self.client.post("/api/v1/wallet/convert/", {"coins": 50}).status_code, 400)  # below minimum
        result = self.client.post("/api/v1/wallet/convert/", {"coins": 150}).data
        self.assertEqual((result["amount"], result["coins_left"]), ("1.50", 100))
        self.assertEqual(self.client.post("/api/v1/wallet/convert/", {"coins": 500}).status_code, 400)  # not enough
        history = self.client.get("/api/v1/wallet/transactions/").data["results"]
        self.assertEqual({(t["kind"], t["unit"]) for t in history}, {("convert", "coins"), ("convert", "money")})

    def test_referral_link_pays_coins_after_the_friend_verifies(self):
        code = get_wallet(self.user).referral_code
        self.client.credentials()
        response = self.client.post("/api/v1/auth/register/", {"email": "friend@example.com", "password": "Gr1d-Bot-2026!xq",
                                                               "first_name": "Ali", "ref": code.lower()})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(get_wallet(self.user).coins, 0)  # nothing before the friend proves the e-mail
        verified = self.client.post("/api/v1/auth/verify-email/", {"email": "friend@example.com", "code": self.last_code()})
        self.assertEqual(verified.status_code, 200, verified.content)
        self.assertEqual(get_wallet(self.user).coins, 100)
        friend = User.objects.get(email="friend@example.com")
        self.assertEqual(get_wallet(friend).coins, 50)
        from apps.wallet.services import reward_referral

        self.assertFalse(reward_referral(friend))  # paid once only
        self.assertEqual(get_wallet(self.user).coins, 100)

    @override_settings(**AI)
    def test_ai_approves_a_correct_receipt_and_emails_the_customer(self):
        self.mock_ai(lambda call: chat_response(receipt_json()))
        fake = FakeTelegram()
        with mock.patch("apps.wallet.telegram_review.api", fake):
            response = self.upload()
        self.assertEqual(response.status_code, 201, response.content)
        topup = TopUpRequest.objects.get()
        self.assertEqual((topup.status, topup.decided_by), ("approved", "ai"))
        method, payload = fake.calls[0]  # managers see the receipt and the confirmation too
        self.assertEqual(method, "sendPhoto")
        self.assertIn("Подтверждено автоматически", payload["caption"])
        self.assertNotIn("reply_markup", payload)
        self.assertNotIn("Почему вручную", payload["caption"])
        self.assertEqual(get_wallet(self.user).balance, Decimal("150.00"))
        self.assertTrue(any("150.00 TJS" in m.subject for m in mail.outbox))
        self.assertEqual(self.upload().status_code, 409)  # the same file cannot be used twice

    @override_settings(**AI)
    def test_doubtful_receipt_goes_to_telegram_and_managers_decide(self):
        fake = FakeTelegram()
        self.mock_ai(lambda call: chat_response(receipt_json(amount="15.00")))  # amount does not match
        with mock.patch("apps.wallet.telegram_review.api", fake):
            self.upload()
            topup = TopUpRequest.objects.get()
            self.assertEqual(topup.status, "review")
            self.assertIn("amount_mismatch", topup.ai_result["reasons"])
            method, payload = fake.calls[0]
            self.assertEqual(method, "sendPhoto")
            self.assertIn("✅ Принять", json.dumps(payload["reply_markup"], ensure_ascii=False))
            topup.refresh_from_db()

            # someone outside the group cannot press the buttons
            stranger = {"callback_query": {"id": "c0", "data": f"wt:a:{topup.pk}", "from": {"id": 9},
                                           "message": {"chat": {"id": -999}, "message_id": topup.telegram_message_id}}}
            telegram_review.handle_update(stranger)
            topup.refresh_from_db()
            self.assertEqual(topup.status, "review")

            telegram_review.handle_update({"callback_query": {"id": "c1", "data": f"wt:a:{topup.pk}",
                                                              "from": {"id": 7, "username": "boss"},
                                                              "message": {"chat": {"id": -1001}, "message_id": topup.telegram_message_id}}})
        topup.refresh_from_db()
        self.assertEqual((topup.status, topup.decided_by), ("approved", "telegram:@boss"))
        self.assertEqual(get_wallet(self.user).balance, Decimal("150.00"))

    @override_settings(**AI)
    def test_decline_with_reason_written_as_a_reply(self):
        fake = FakeTelegram()
        self.mock_ai(lambda call: chat_response(receipt_json(edited_signs=True)))
        with mock.patch("apps.wallet.telegram_review.api", fake):
            self.upload()
            topup = TopUpRequest.objects.get()
            telegram_review.handle_update({"callback_query": {"id": "c1", "data": f"wt:r:{topup.pk}",
                                                              "from": {"id": 7, "username": "boss"},
                                                              "message": {"chat": {"id": -1001}, "message_id": topup.telegram_message_id}}})
            topup.refresh_from_db()
            self.assertEqual(topup.status, "review")  # waiting for the reason
            self.assertTrue(fake.calls[-2][1]["reply_markup"]["force_reply"])
            telegram_review.handle_update({"message": {"message_id": 900, "text": "Сумма на чеке подделана",
                                                       "chat": {"id": -1001}, "from": {"id": 7, "username": "boss"},
                                                       "reply_to_message": {"message_id": topup.telegram_prompt_id}}})
        topup.refresh_from_db()
        self.assertEqual((topup.status, topup.reject_reason), ("rejected", "Сумма на чеке подделана"))
        self.assertEqual(get_wallet(self.user).balance, Decimal("0.00"))
        rejection = next(m for m in mail.outbox if "не подтверждено" in m.subject or "not confirmed" in m.subject)
        self.assertIn("Сумма на чеке подделана", rejection.alternatives[0][0])

    @override_settings(**{**AI, "GEMINI_API_KEYS": []})
    def test_without_ai_everything_goes_to_humans(self):
        with mock.patch("apps.wallet.telegram_review.api", FakeTelegram()):
            self.upload()
        topup = TopUpRequest.objects.get()
        self.assertEqual(topup.status, "review")
        self.assertIn("ai_unavailable", topup.ai_result["reasons"])

    @override_settings(**AI)
    def test_reused_transaction_number_is_never_auto_approved(self):
        self.mock_ai(lambda call: chat_response(receipt_json(txn="SAME-1")))
        self.upload()
        with mock.patch("apps.wallet.telegram_review.api", FakeTelegram()):
            self.upload(content=PNG + b"different-image")
        second = TopUpRequest.objects.order_by("-created_at").first()
        self.assertEqual(second.status, "review")
        self.assertIn("transaction_already_used", second.ai_result["reasons"])

    def test_pay_plan_from_balance(self):
        wallet = get_wallet(self.user)
        too_poor = self.client.post("/api/v1/billing/checkout/", {"plan": "pro", "months": 1, "provider": "wallet"})
        self.assertEqual(too_poor.status_code, 400)
        WalletTransaction.objects.create(wallet=wallet, kind="adjustment", unit="money", amount=Decimal("1000"),
                                         balance_after=Decimal("1000"))
        Wallet.objects.filter(pk=wallet.pk).update(balance=Decimal("1000"))
        paid = self.client.post("/api/v1/billing/checkout/", {"plan": "pro", "months": 1, "provider": "wallet"})
        self.assertEqual(paid.status_code, 201, paid.content)
        self.assertEqual(paid.data["status"], "paid")
        wallet.refresh_from_db()
        self.assertLess(wallet.balance, Decimal("1000"))
        self.assertEqual(self.client.get("/api/v1/billing/subscription/").data["plan"]["code"], "pro")

    @override_settings(**{**AI, "GEMINI_API_KEYS": []})
    def test_staff_can_review_wallet_topup_via_api(self):
        with mock.patch("apps.wallet.telegram_review.api", FakeTelegram()):
            created = self.upload(amount="200.00")
            created2 = self.upload(amount="75.00", content=PNG + b"second-receipt", name="r2.png")
        self.assertEqual((created.status_code, created2.status_code), (201, 201))
        topup_id = created.data["id"]
        topup2_id = created2.data["id"]

        # Non-staff user cannot access staff wallet endpoints
        self.assertEqual(self.client.get("/api/v1/staff/wallet/topups/").status_code, 403)

        admin = self.make_user(email="staff-wallet@example.com", is_staff=True)
        self.login_as(admin)
        listed = self.client.get("/api/v1/staff/wallet/topups/", {"status": "review"})
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data["count"], 2)
        receipt = self.client.get(f"/api/v1/staff/wallet/topups/{topup_id}/receipt/")
        self.assertEqual(receipt.status_code, 200)

        approved = self.client.post(f"/api/v1/staff/wallet/topups/{topup_id}/review/", {"action": "approve"})
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.data["status"], "approved")
        self.assertIn("staff:staff-wallet@example.com", approved.data["decided_by"])
        self.assertEqual(get_wallet(self.user).balance, Decimal("200.00"))

        # Already-decided top-up cannot be reviewed twice
        again = self.client.post(f"/api/v1/staff/wallet/topups/{topup_id}/review/", {"action": "reject", "reason": "dup"})
        self.assertEqual(again.status_code, 400)

        rejected = self.client.post(f"/api/v1/staff/wallet/topups/{topup2_id}/review/",
                                    {"action": "reject", "reason": "Unclear screenshot"})
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual((rejected.data["status"], rejected.data["reject_reason"]), ("rejected", "Unclear screenshot"))


class InvoiceReceiptTelegramTests(BaseAPITest):
    @override_settings(**AI)
    def test_plan_receipt_goes_to_telegram_and_managers_confirm(self):
        from apps.workspaces.services import ensure_personal_workspace

        owner = self.make_user()
        ensure_personal_workspace(owner)
        self.login_as(owner)
        invoice = self.client.post("/api/v1/billing/checkout/", {"plan": "business", "months": 1, "provider": "manual"}).data
        fake = FakeTelegram()
        with mock.patch("apps.wallet.telegram_review.api", fake):
            with self.captureOnCommitCallbacks(execute=True):
                uploaded = self.client.post(f"/api/v1/billing/invoices/{invoice['id']}/receipt/",
                                            {"receipt": SimpleUploadedFile("check.png", PNG, content_type="image/png")},
                                            format="multipart")
            self.assertEqual(uploaded.data["status"], "under_review", uploaded.content)
            method, payload = fake.calls[0]
            self.assertEqual(method, "sendPhoto")
            self.assertIn(invoice["number"], payload["caption"])
            self.assertIn(f"wi:a:{invoice['id']}", json.dumps(payload["reply_markup"]))
            press = {"callback_query": {"id": "c1", "data": f"wi:a:{invoice['id']}", "from": {"id": 7, "username": "boss"},
                                        "message": {"chat": {"id": -1001}, "message_id": 501}}}
            telegram_review.handle_update(press)
            telegram_review.handle_update(press)  # a second press changes nothing
        self.assertEqual(self.client.get(f"/api/v1/billing/invoices/{invoice['id']}/").data["status"], "paid")
        edits = [d for m, d in fake.calls if m == "editMessageCaption"]
        self.assertEqual(len(edits), 1)
        self.assertIn("Подтверждено", edits[0]["caption"])
