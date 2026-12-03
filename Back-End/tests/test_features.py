"""Telegram payments, media, voice, groups, tags, segments, sequences, integrations, WhatsApp/Instagram, plan payments."""
import hashlib
import hmac
import json
import tempfile
import time
import uuid
from datetime import timedelta
from unittest import mock

import httpx
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from apps.analytics.models import DailyStat
from apps.billing.models import Invoice
from apps.billing.services import get_plan
from apps.bots.models import Bot, Contact, Lead
from apps.common.net import SafeResponse
from apps.integrations.models import IntegrationDelivery
from apps.runtime.models import Attachment, Broadcast, Order, SequenceSubscription
from apps.runtime.tasks import run_scheduler
from apps.workspaces.services import ensure_personal_workspace

from .base import BaseAPITest, chat_response

TG_TOKEN = "123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw1"
MEDIA = tempfile.mkdtemp(prefix="botdelus-test-media-")


class FakeTelegram:
    def __init__(self, username="shop_test_bot", bot_id=987654):
        self.calls, self.username, self.bot_id = [], username, bot_id

    def __call__(self, client, method, payload=None, timeout=20):
        self.calls.append((method, payload or {}))
        if method == "getMe":
            return {"id": self.bot_id, "is_bot": True, "username": self.username, "first_name": "Shop"}
        return {"message_id": len(self.calls)} if method.startswith("send") else True

    def sent(self, method="sendMessage"):
        return [p for m, p in self.calls if m == method]


@override_settings(TELEGRAM_WEBHOOK_BASE_URL="https://api.botdelus.test", MEDIA_ROOT=MEDIA)
class TelegramFeatureTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = self.make_user()
        self.login_as(self.owner)
        self.tg = FakeTelegram()
        patcher = mock.patch("apps.bots.telegram.TelegramClient.call",
                             lambda client, method, payload=None, timeout=20: self.tg(client, method, payload, timeout))
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_bot(self, template, **settings_patch):
        bot = self.client.post("/api/v1/bots/", {"name": "Shop", "template": template}).data
        if settings_patch:
            response = self.client.patch(f"/api/v1/bots/{bot['id']}/", settings_patch, format="json")
            self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client.post(f"/api/v1/bots/{bot['id']}/telegram/", {"token": TG_TOKEN}).status_code, 200)
        self.assertEqual(self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {}).status_code, 201)
        secret = next(p for m, p in self.tg.calls if m == "setWebhook")["secret_token"]
        return bot["id"], secret

    def update(self, bot_id, secret, payload, update_id=[1000]):
        update_id[0] += 1
        response = self.client.post(f"/webhooks/telegram/{bot_id}/", {"update_id": update_id[0], **payload},
                                    format="json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=secret)
        self.assertEqual(response.status_code, 200)

    @staticmethod
    def msg(text="", chat_id=777, chat_type="private", **extra):
        return {"message": {"message_id": 1, "text": text, "chat": {"id": chat_id, "type": chat_type},
                            "from": {"id": 777, "first_name": "Ali", "language_code": "ru"}, **extra}}

    def test_phone_button_stars_payment_tag_lead_and_refund(self):
        bot_id, secret = self.make_bot("paid-service")
        self.update(bot_id, secret, self.msg("/start"))
        menu = self.tg.sent()[-1]["reply_markup"]["inline_keyboard"]
        self.update(bot_id, secret, {"callback_query": {"id": "cb", "data": menu[0][0]["callback_data"],
                                                        "from": {"id": 777, "first_name": "Ali"},
                                                        "message": {"chat": {"id": 777, "type": "private"}}}})
        self.update(bot_id, secret, self.msg("Ali"))
        keyboard = self.tg.sent()[-1]["reply_markup"]["keyboard"]
        self.assertTrue(keyboard[0][0]["request_contact"])
        self.update(bot_id, secret, self.msg("", contact={"phone_number": "+992900111222", "first_name": "Ali"}))
        invoice = self.tg.sent("sendInvoice")[-1]
        self.assertEqual((invoice["currency"], invoice["prices"][0]["amount"], invoice["provider_token"]), ("XTR", 250, ""))
        order = Order.objects.get(payload=invoice["payload"])
        self.update(bot_id, secret, {"pre_checkout_query": {"id": "pcq", "currency": "XTR", "total_amount": 250,
                                                            "invoice_payload": order.payload,
                                                            "from": {"id": 777}}})
        self.assertTrue(self.tg.sent("answerPreCheckoutQuery")[-1]["ok"])
        self.update(bot_id, secret, self.msg("", successful_payment={
            "currency": "XTR", "total_amount": 250, "invoice_payload": order.payload,
            "telegram_payment_charge_id": "stxCharge1", "provider_payment_charge_id": ""}))
        order.refresh_from_db()
        self.assertEqual(order.status, "paid")
        contact = Contact.objects.get(bot_id=bot_id, external_id="777")
        self.assertEqual(contact.phone, "+992900111222")
        self.assertIn("paid", contact.tags)
        self.assertEqual(Lead.objects.get(bot_id=bot_id).data["phone"], "+992900111222")
        thanks = [p for p in self.tg.sent() if "Ali" in p["text"] and "✅" in p["text"]][-1]
        self.assertEqual(thanks["reply_markup"], {"remove_keyboard": True})
        self.assertEqual(DailyStat.objects.get(bot_id=bot_id).payments, 1)
        orders = self.client.get(f"/api/v1/bots/{bot_id}/orders/?status=paid")
        self.assertEqual(orders.data["count"], 1)
        refund = self.client.post(f"/api/v1/bots/{bot_id}/orders/{order.pk}/refund/")
        self.assertEqual(refund.data["status"], "refunded", refund.content)
        self.assertEqual(self.tg.sent("refundStarPayment")[-1]["telegram_payment_charge_id"], "stxCharge1")

    def test_pre_checkout_rejects_wrong_amount(self):
        bot_id, secret = self.make_bot("paid-service")
        bot = Bot.objects.get(pk=bot_id)
        contact = Contact.objects.create(bot=bot, channel="telegram", external_id="777")
        Order.objects.create(bot=bot, contact=contact, channel="telegram", title="x", amount=250, currency="XTR",
                             minor_amount=250, payload="p1")
        self.update(bot_id, secret, {"pre_checkout_query": {"id": "q", "currency": "XTR", "total_amount": 1,
                                                            "invoice_payload": "p1"}})
        self.assertFalse(self.tg.sent("answerPreCheckoutQuery")[-1]["ok"])

    @override_settings(GROQ_API_KEYS=["gsk_test"], OPENROUTER_API_KEYS=[])
    def test_voice_message_is_transcribed_and_answered_by_ai(self):
        def responder(call):
            if call["url"].endswith("/audio/transcriptions"):
                return httpx.Response(200, json={"text": "Сколько стоит доставка?"})
            return chat_response("Доставка бесплатная 🚚")

        ai = self.mock_ai(responder)
        bot_id, secret = self.make_bot("ai-assistant")
        self.update(bot_id, secret, self.msg("/start"))
        with mock.patch("apps.bots.telegram.TelegramClient.download_file", return_value=(b"OggS", "voice/file_1.oga")):
            self.update(bot_id, secret, self.msg("", voice={"file_id": "VOICE1", "duration": 3,
                                                            "mime_type": "audio/ogg", "file_size": 2048}))
        attachment = Attachment.objects.get(bot_id=bot_id, kind="voice")
        self.assertEqual(attachment.data["transcript"], "Сколько стоит доставка?")
        self.assertIn("Доставка бесплатная", self.tg.sent()[-1]["text"])
        self.assertIn("Сколько стоит доставка?", ai.calls[-1]["body"]["messages"][-1]["content"])

    def test_group_mentions_mode(self):
        bot_id, secret = self.make_bot("customer-support", group_mode="mentions")
        before = len(self.tg.sent())
        self.update(bot_id, secret, self.msg("just chatting", chat_id=-100500, chat_type="supergroup"))
        self.assertEqual(len(self.tg.sent()), before)
        self.update(bot_id, secret, self.msg("@shop_test_bot hello", chat_id=-100500, chat_type="supergroup"))
        self.assertGreater(len(self.tg.sent()), before)
        self.assertEqual(self.tg.sent()[-1]["chat_id"], -100500)

    def test_tags_segmented_and_scheduled_broadcast_and_sequences(self):
        bot_id, secret = self.make_bot("customer-support")
        sequence = self.client.post(f"/api/v1/bots/{bot_id}/sequences/", {
            "name": "Welcome chain", "trigger": "first_message",
            "steps": [{"delay_minutes": 0, "text": "Day 1 for {{first_name}}"},
                      {"delay_minutes": 1440, "text": "Day 2"}]}, format="json")
        self.assertEqual(sequence.status_code, 201, sequence.content)
        self.update(bot_id, secret, self.msg("/start"))
        bot = Bot.objects.get(pk=bot_id)
        Contact.objects.filter(bot=bot, external_id="777").update(tags=["vip"])
        Contact.objects.create(bot=bot, channel="telegram", external_id="888", first_name="Vali", tags=["new"],
                               last_seen_at=timezone.now())
        self.assertEqual(SequenceSubscription.objects.get().next_step, 0)
        run_scheduler()
        self.assertEqual(self.tg.sent()[-1]["text"], "Day 1 for Ali")
        sub = SequenceSubscription.objects.get()
        self.assertEqual((sub.next_step, sub.status), (1, "active"))
        preview = self.client.post(f"/api/v1/bots/{bot_id}/broadcasts/audience/",
                                   {"segment": {"tags_any": ["vip"]}}, format="json")
        self.assertEqual(preview.data["count"], 1)
        before = len(self.tg.sent())
        with self.captureOnCommitCallbacks(execute=True):
            now = self.client.post(f"/api/v1/bots/{bot_id}/broadcasts/", {
                "text": "Hi {{first_name}} 🔥", "segment": {"tags_any": ["vip"]}}, format="json")
        self.assertEqual(now.status_code, 201, now.content)
        self.assertEqual(len(self.tg.sent()) - before, 1)
        self.assertEqual(self.tg.sent()[-1]["text"], "Hi Ali 🔥")
        later = self.client.post(f"/api/v1/bots/{bot_id}/broadcasts/", {
            "text": "Sale", "scheduled_at": (timezone.now() + timedelta(hours=1)).isoformat()}, format="json")
        self.assertEqual(later.data["status"], "scheduled")
        Broadcast.objects.filter(pk=later.data["id"]).update(scheduled_at=timezone.now() - timedelta(minutes=1))
        SequenceSubscription.objects.update(next_run_at=timezone.now() - timedelta(minutes=1))
        run_scheduler()
        self.assertEqual(Broadcast.objects.get(pk=later.data["id"]).status, "done")
        self.assertEqual(Broadcast.objects.get(pk=later.data["id"]).sent, 2)
        self.assertEqual(SequenceSubscription.objects.get().status, "completed")
        past = self.client.post(f"/api/v1/bots/{bot_id}/broadcasts/", {
            "text": "x", "scheduled_at": (timezone.now() - timedelta(hours=1)).isoformat()}, format="json")
        self.assertEqual(past.data["error"]["code"], "broadcasts.schedule_past")


@override_settings(MEDIA_ROOT=MEDIA)
class PlaygroundFeatureTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.login_as(self.make_user())

    def test_media_question_payment_test_mode_and_tags(self):
        bot = self.client.post("/api/v1/bots/", {"name": "Docs"}).data
        graph = {"nodes": [
            {"id": "start", "type": "start", "data": {}},
            {"id": "q", "type": "question", "data": {"text": "Send your passport photo", "variable": "passport",
                                                     "input_type": "photo"}},
            {"id": "loc", "type": "question", "data": {"text": "Where are you?", "variable": "place",
                                                       "input_type": "location"}},
            {"id": "pay", "type": "payment", "data": {"title": "Visa fee", "amount": "100", "currency": "XTR"}},
            {"id": "tag", "type": "tag", "data": {"action": "add", "tags": ["client"]}},
            {"id": "ok", "type": "end", "data": {"text": "Done at {{place}}"}},
            {"id": "no", "type": "end", "data": {"text": "Not paid"}},
        ], "edges": [{"id": "1", "source": "start", "target": "q"}, {"id": "2", "source": "q", "target": "loc"},
                     {"id": "3", "source": "loc", "target": "pay"},
                     {"id": "4", "source": "pay", "target": "tag", "sourceHandle": "paid"},
                     {"id": "5", "source": "pay", "target": "no", "sourceHandle": "not_paid"},
                     {"id": "6", "source": "tag", "target": "ok"}]}
        self.assertEqual(self.client.put(f"/api/v1/bots/{bot['id']}/flow/", {"graph": graph}, format="json").status_code, 200)
        self.assertTrue(self.client.post(f"/api/v1/bots/{bot['id']}/flow/validate/", {}).data["valid"])
        url = f"/api/v1/bots/{bot['id']}/playground/"
        self.client.post(url, {"reset": True}, format="json")
        wrong = self.client.post(url, {"text": "hello"}, format="json").data
        self.assertIn("photo", wrong["messages"][0]["text"].lower())
        self.client.post(url, {"attachment_type": "photo"}, format="json")
        location = self.client.post(url, {"attachment_type": "location"}, format="json").data
        pay_button = location["messages"][-1]["buttons"][0]
        self.assertEqual(location["state"]["variables"]["place"], "38.5598,68.787")
        done = self.client.post(url, {"button": pay_button["id"]}, format="json").data
        self.assertEqual(done["messages"][-1]["text"], "Done at 38.5598,68.787")
        self.assertEqual(done["state"]["tags"], ["client"])

    def test_web_widget_file_upload(self):
        bot = self.client.post("/api/v1/bots/", {"name": "Web", "template": "ai-assistant"}).data
        self.client.patch(f"/api/v1/bots/{bot['id']}/", {"web_enabled": True}, format="json")
        self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {})
        start = self.client.post(f"/api/v1/public/bots/{bot['id']}/chat/", {"start": True}).data
        upload = SimpleUploadedFile("photo.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64, content_type="image/png")
        response = self.client.post(f"/api/v1/public/bots/{bot['id']}/chat/upload/",
                                    {"session_id": start["session_id"], "file": upload}, format="multipart")
        self.assertEqual(response.status_code, 200, response.content)
        attachment = Attachment.objects.get(bot_id=bot["id"])
        self.assertTrue(attachment.file.name.endswith(".png"))
        download = self.client.get(f"/api/v1/bots/{bot['id']}/attachments/{attachment.pk}/download/")
        self.assertEqual(download.status_code, 200)
        bad = SimpleUploadedFile("x.exe", b"MZ", content_type="application/x-msdownload")
        self.assertEqual(self.client.post(f"/api/v1/public/bots/{bot['id']}/chat/upload/",
                                          {"session_id": start["session_id"], "file": bad}, format="multipart")
                         .data["error"]["code"], "runtime.upload_type")


@override_settings(ALLOW_PRIVATE_NETWORK_URLS=True)
class IntegrationTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.login_as(self.make_user())

    def create(self, **payload):
        response = self.client.post("/api/v1/integrations/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def test_signed_webhook_receives_leads_from_bots(self):
        integration = self.create(kind="webhook", name="Zapier", config={"url": "https://hooks.example.com/bg"},
                                  events=["lead.created"])
        secret = integration["info"]["signing_secret"]
        captured = []

        def fake_request(method, url, **kwargs):
            captured.append((url, kwargs["headers"], kwargs["content"]))
            return SafeResponse(200, {}, b"ok", url)

        bot = self.client.post("/api/v1/bots/", {"name": "Leads", "template": "lead-generation"}).data
        self.client.patch(f"/api/v1/bots/{bot['id']}/", {"web_enabled": True}, format="json")
        self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {})
        base = f"/api/v1/public/bots/{bot['id']}/chat/"
        session = self.client.post(base, {"start": True}).data["session_id"]
        with mock.patch("apps.common.net.safe_request", fake_request), self.captureOnCommitCallbacks(execute=True):
            for text in ("Dilnoza", "1", "+992935556677"):
                self.client.post(base, {"session_id": session, "text": text})
        url, headers, body = captured[-1]
        self.assertEqual(url, "https://hooks.example.com/bg")
        self.assertEqual(headers["X-BotDelus-Event"], "lead.created")
        expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        self.assertEqual(headers["X-BotDelus-Signature"], expected)
        self.assertEqual(json.loads(body)["data"]["lead"]["data"]["phone"], "+992935556677")
        self.assertEqual(IntegrationDelivery.objects.get().status, "success")

    def test_bitrix_amocrm_and_google_sheets(self):
        ai = self.mock_ai(lambda call: httpx.Response(200, json=[{"id": 55}] if "amocrm" in call["url"]
                                                        else {"result": 1}))
        bitrix = self.create(kind="bitrix24", name="B24", secrets={"webhook_url": "https://my.bitrix24.ru/rest/1/abc/"})
        self.assertEqual(self.client.post(f"/api/v1/integrations/{bitrix['id']}/test/").data["status"], "success")
        self.assertTrue(ai.calls[-1]["url"].endswith("/rest/1/abc/crm.lead.add.json"))
        self.assertEqual(ai.calls[-1]["body"]["fields"]["PHONE"][0]["VALUE"], "+992900000000")
        amo = self.create(kind="amocrm", name="amo", config={"subdomain": "mycompany"},
                          secrets={"access_token": "long-lived"})
        amo_result = self.client.post(f"/api/v1/integrations/{amo['id']}/test/").data
        self.assertEqual(amo_result["status"], "success", amo_result)
        self.assertEqual([c["url"].rsplit("/api/v4/", 1)[1] for c in ai.calls[-2:]], ["leads/complex", "leads/notes"])
        sheets = self.create(kind="google_sheets", name="Sheet", config={"spreadsheet_id": "SHEET1"},
                             secrets={"service_account": json.dumps({"client_email": "bot@x.iam.gserviceaccount.com",
                                                                     "private_key": "-----BEGIN PRIVATE KEY-----"})})
        self.assertEqual(sheets["info"]["service_account_email"], "bot@x.iam.gserviceaccount.com")
        with mock.patch("apps.integrations.connectors.google_access_token", return_value="ya29.token"):
            result = self.client.post(f"/api/v1/integrations/{sheets['id']}/test/").data
        self.assertEqual(result["status"], "success")
        self.assertIn("spreadsheets/SHEET1/values/", ai.calls[-1]["url"])
        self.assertEqual(ai.calls[-1]["body"]["values"][0][0], "Date")  # header row on first write
        bad = self.client.post("/api/v1/integrations/", {"kind": "amocrm", "name": "x", "config": {"subdomain": "Bad Name"}},
                               format="json")
        self.assertEqual(bad.data["error"]["code"], "integrations.invalid_config")


class MetaChannelTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.login_as(self.make_user())
        bot = self.client.post("/api/v1/bots/", {"name": "Support", "template": "customer-support"}).data
        self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {})
        self.bot_id = bot["id"]

    def connect(self, kind, external_id=""):
        def responder(call):
            if "fields=" in call["url"]:
                return httpx.Response(200, json={"verified_name": "Shop TJ", "display_phone_number": "+992 90 000",
                                                 "user_id": "178414", "username": "shop.tj"})
            return httpx.Response(200, json={"messages": [{"id": "wamid.1"}], "message_id": "m1"})

        self.ai = self.mock_ai(responder)
        response = self.client.post(f"/api/v1/bots/{self.bot_id}/channels/", {
            "kind": kind, "external_id": external_id, "access_token": "EAAG-token", "app_secret": "app-secret"})
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def post_event(self, connection, payload, secret="app-secret"):
        body = json.dumps(payload).encode()
        signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return self.client.generic("POST", f"/webhooks/meta/{connection['id']}/", body,
                                   content_type="application/json", HTTP_X_HUB_SIGNATURE_256=signature)

    def test_whatsapp_verify_receive_and_interactive_reply(self):
        connection = self.connect("whatsapp", "1098765")
        self.assertEqual(connection["display_name"], "Shop TJ")
        verify = self.client.get(f"/webhooks/meta/{connection['id']}/", {
            "hub.mode": "subscribe", "hub.verify_token": connection["verify_token"], "hub.challenge": "42"})
        self.assertEqual(verify.content, b"42")

        def wa(message):
            return {"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {
                "contacts": [{"wa_id": "992900000001", "profile": {"name": "Farrukh S"}}],
                "messages": [{"from": "992900000001", "id": f"wamid.{uuid.uuid4().hex}", **message}]}}]}]}

        self.assertEqual(self.post_event(connection, wa({"type": "text", "text": {"body": "salom"}})).status_code, 200)
        sends = [c["body"] for c in self.ai.calls if c["url"].endswith("/1098765/messages")]
        self.assertEqual(sends[0]["type"], "text")
        menu = sends[-1]
        self.assertEqual(menu["interactive"]["type"], "list")
        row = menu["interactive"]["action"]["sections"][0]["rows"][2]
        self.post_event(connection, wa({"type": "interactive", "interactive": {
            "type": "list_reply", "list_reply": {"id": row["id"], "title": row["title"]}}}))
        contact = Contact.objects.get(channel="whatsapp", external_id="992900000001")
        self.assertEqual(contact.first_name, "Farrukh")
        self.assertTrue(contact.conversations.get().current_node_id.startswith("question"))
        self.assertEqual(self.post_event(connection, wa({"type": "text", "text": {"body": "x"}}),
                                         secret="wrong").status_code, 403)

    def test_instagram_quick_replies(self):
        connection = self.connect("instagram")
        self.assertEqual(connection["external_id"], "178414")
        payload = {"object": "instagram", "entry": [{"messaging": [
            {"sender": {"id": "IGSID1"}, "recipient": {"id": "178414"}, "message": {"mid": "mid.1", "text": "hi"}}]}]}
        self.assertEqual(self.post_event(connection, payload).status_code, 200)
        sends = [c["body"] for c in self.ai.calls if c["url"].endswith("/me/messages")]
        self.assertEqual(len(sends[-1]["message"]["quick_replies"]), 4)
        self.post_event(connection, payload)  # duplicate mid is ignored
        self.assertEqual(Contact.objects.get(channel="instagram").messages_count, 1)


@override_settings(MEDIA_ROOT=MEDIA, STRIPE_SECRET_KEY="sk_test_x", STRIPE_WEBHOOK_SECRET="whsec_test")
class PlatformPaymentTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = self.make_user()
        self.workspace = ensure_personal_workspace(self.owner)
        self.login_as(self.owner)

    def test_bank_transfer_receipt_and_staff_approval(self):
        methods = self.client.get("/api/v1/billing/payment-methods/").data
        self.assertTrue(methods["manual"]["enabled"])
        invoice = self.client.post("/api/v1/billing/checkout/", {"plan": "business", "months": 12,
                                                                  "provider": "manual"}).data
        self.assertEqual(invoice["amount"], "758.40")
        receipt = SimpleUploadedFile("check.png", b"\x89PNG" + b"0" * 32, content_type="image/png")
        uploaded = self.client.post(f"/api/v1/billing/invoices/{invoice['id']}/receipt/", {"receipt": receipt},
                                    format="multipart")
        self.assertEqual(uploaded.data["status"], "under_review", uploaded.content)
        self.login_as(self.make_user(email="staff@example.com", is_staff=True))
        queue = self.client.get("/api/v1/staff/invoices/?status=under_review")
        self.assertEqual(queue.data["count"], 1)
        self.assertEqual(self.client.get(f"/api/v1/staff/invoices/{invoice['id']}/receipt/").status_code, 200)
        approved = self.client.post(f"/api/v1/staff/invoices/{invoice['id']}/review/", {"action": "approve"})
        self.assertEqual(approved.data["status"], "paid")
        self.assertEqual(get_plan(self.workspace).code, "business")

    def test_stripe_checkout_and_signed_webhook(self):
        ai = self.mock_ai(lambda call: httpx.Response(200, json={"id": "cs_test_1",
                                                                 "url": "https://checkout.stripe.com/c/pay/cs_test_1"}))
        invoice = self.client.post("/api/v1/billing/checkout/", {"plan": "pro", "provider": "stripe"}).data
        self.assertEqual(invoice["checkout_url"], "https://checkout.stripe.com/c/pay/cs_test_1")
        self.assertIn("api.stripe.com/v1/checkout/sessions", ai.calls[-1]["url"])
        event = json.dumps({"type": "checkout.session.completed", "data": {"object": {
            "id": "cs_test_1", "payment_status": "paid", "payment_intent": "pi_1",
            "metadata": {"invoice_id": invoice["id"]}}}}).encode()
        stamp = str(int(time.time()))
        signature = hmac.new(b"whsec_test", f"{stamp}.".encode() + event, hashlib.sha256).hexdigest()
        bad = self.client.generic("POST", "/webhooks/stripe/", event, content_type="application/json",
                                  HTTP_STRIPE_SIGNATURE=f"t={stamp},v1=deadbeef")
        self.assertEqual(bad.status_code, 400)
        ok = self.client.generic("POST", "/webhooks/stripe/", event, content_type="application/json",
                                 HTTP_STRIPE_SIGNATURE=f"t={stamp},v1={signature}")
        self.assertTrue(ok.json()["handled"])
        self.assertEqual(Invoice.objects.get(pk=invoice["id"]).status, "paid")
        self.assertEqual(get_plan(self.workspace).code, "pro")
        self.assertEqual(self.client.post("/api/v1/billing/checkout/", {"plan": "free"}).data["error"]["code"],
                         "payments.free_plan")
