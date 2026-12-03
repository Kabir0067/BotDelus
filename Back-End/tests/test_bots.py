import json
from unittest import mock

from django.test import override_settings

from apps.analytics.models import DailyStat
from apps.bots.models import Bot, Contact, FAQEntry, KnowledgeChunk, Lead
from apps.bots.knowledge import stem
from apps.flows.templates import TEMPLATE_SLUGS, template_graph
from apps.flows.validator import validate_graph
from apps.runtime.models import Conversation, Message
from apps.workspaces.models import Membership

from .base import BaseAPITest, chat_response

AI_KEYS = {"GROQ_API_KEYS": ["gsk_one"], "OPENROUTER_API_KEYS": ["sk-or-one"]}
TG_TOKEN = "123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw1"


class FlowValidationTests(BaseAPITest):
    def test_all_templates_are_valid_in_both_languages(self):
        for slug in TEMPLATE_SLUGS:
            for lang in ("en", "ru"):
                report = validate_graph(template_graph(slug, lang), lang)
                self.assertTrue(report["valid"], f"{slug}/{lang}: {report['errors']}")

    def test_validator_reports_node_errors_in_russian(self):
        graph = {"nodes": [
            {"id": "s", "type": "start", "data": {}},
            {"id": "b", "type": "buttons", "data": {"text": "", "buttons": [{"id": "x", "label": ""}]}},
            {"id": "q", "type": "question", "data": {"text": "?", "variable": "bad name"}},
        ], "edges": [{"id": "e", "source": "s", "target": "b"}, {"id": "e2", "source": "b", "target": "q",
                                                                  "sourceHandle": "nope"}]}
        report = validate_graph(graph, "ru")
        codes = {e["code"] for e in report["errors"]}
        self.assertFalse(report["valid"])
        self.assertTrue({"text_required", "button_label_invalid", "variable_invalid", "invalid_handle"} <= codes)
        self.assertTrue(all(any("а" <= ch <= "я" for ch in e["message"].lower()) for e in report["errors"]))

    def test_russian_stemming(self):
        self.assertEqual(stem("доставка"), stem("доставку"))
        self.assertEqual(stem("оплата"), stem("оплатить"))


class BotAPITests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()
        self.login_as(self.user)

    def create_bot(self, template="customer-support", **extra):
        response = self.client.post("/api/v1/bots/", {"name": "Support", "template": template, **extra})
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def playground(self, bot_id, **payload):
        response = self.client.post(f"/api/v1/bots/{bot_id}/playground/", payload, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.data

    def test_create_publish_and_versions(self):
        bot = self.create_bot()
        flow = self.client.get(f"/api/v1/bots/{bot['id']}/flow/").data
        self.assertGreater(len(flow["graph"]["nodes"]), 5)
        conflict = self.client.put(f"/api/v1/bots/{bot['id']}/flow/", {"graph": flow["graph"], "revision": 999},
                                   format="json")
        self.assertEqual(conflict.status_code, 409)
        published = self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {"note": "v1"})
        self.assertEqual(published.status_code, 201, published.content)
        self.assertEqual(published.data["bot"]["status"], "active")
        self.assertEqual(published.data["version"]["number"], 1)
        broken = {"nodes": [{"id": "x", "type": "message", "data": {"text": "hi"}}], "edges": []}
        self.client.put(f"/api/v1/bots/{bot['id']}/flow/", {"graph": broken}, format="json")
        rejected = self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {})
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(rejected.data["error"]["code"], "flows.invalid")
        restored = self.client.post(f"/api/v1/bots/{bot['id']}/versions/1/restore/")
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(len(self.client.get(f"/api/v1/bots/{bot['id']}/versions/").data), 1)

    def test_playground_full_conversation(self):
        bot = self.create_bot()
        start = self.playground(bot["id"], reset=True)
        self.assertEqual(len(start["messages"]), 2)
        menu = start["messages"][-1]
        self.assertTrue(start["state"]["waiting"])
        request_btn = next(b for b in menu["buttons"] if "request" in b["label"].lower() or "заявк" in b["label"].lower())
        step = self.playground(bot["id"], button=request_btn["id"])
        self.assertTrue(step["state"]["current_node"].startswith("question"))
        self.assertEqual(step["trace"][0]["info"], "choice=request")
        self.playground(bot["id"], text="Alex")
        invalid = self.playground(bot["id"], text="12")
        self.assertIn("phone", invalid["messages"][0]["text"].lower())
        self.playground(bot["id"], text="+992 900 12 34 56")
        done = self.playground(bot["id"], text="Need help")
        self.assertIn("Alex", done["messages"][0]["text"])
        self.assertEqual(done["state"]["variables"]["phone"], "+992900123456")
        self.assertFalse(Lead.objects.exists())  # playground never creates real leads
        restart = self.playground(bot["id"], text="/start")
        self.assertEqual(len(restart["messages"]), 2)

    @override_settings(**AI_KEYS)
    def test_playground_ai_chat_and_exit(self):
        bot = self.create_bot()
        self.client.post(f"/api/v1/bots/{bot['id']}/knowledge/text/", {
            "title": "Delivery", "content": "Доставка по городу бесплатная от 200 сомони. Работаем с 9 до 21."})
        mock_ai = self.mock_ai(lambda call: chat_response("Доставка бесплатная от 200 сомони."))
        start = self.playground(bot["id"], reset=True)
        faq_button = start["messages"][-1]["buttons"][0]
        self.playground(bot["id"], button=faq_button["id"])
        answer = self.playground(bot["id"], text="Сколько стоит доставку?")
        self.assertEqual(answer["messages"][0]["text"], "Доставка бесплатная от 200 сомони.")
        self.assertTrue(answer["messages"][0]["ai"])
        system = mock_ai.calls[-1]["body"]["messages"][0]["content"]
        self.assertIn("200 сомони", system)  # knowledge retrieved with Russian morphology
        back = self.playground(bot["id"], text="/menu")
        self.assertTrue(back["messages"][-1]["buttons"])

    @override_settings(**AI_KEYS)
    def test_magic_builder_ai_and_template_fallback(self):
        spec = {"name": "Pizza Pro", "description": "Pizza delivery", "welcome_message": "Hi {{first_name}} 🍕",
                "menu_prompt": "Choose", "system_prompt": "You are a pizza assistant.",
                "menu": [{"label": "🍕 Menu", "type": "link", "content": "Our menu", "url": "https://example.com"},
                         {"label": "📝 Order", "type": "lead", "content": "Thanks!", "fields": ["name", "phone"]},
                         {"label": "💬 Ask", "type": "ai", "content": "Ask me"}],
                "faq": [{"q": "Do you deliver at night?", "a": "Until 23:00."}], "lead_success": "Thanks!"}
        self.mock_ai(lambda call: chat_response(json.dumps(spec)))
        response = self.client.post("/api/v1/bots/magic/", {"description": "Pizza delivery with online orders"})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.data["source"], "ai")
        bot = Bot.objects.get(pk=response.data["bot"]["id"])
        self.assertEqual(bot.name, "Pizza Pro")
        self.assertEqual(FAQEntry.objects.filter(bot=bot).count(), 1)
        self.assertTrue(validate_graph(bot.flow.graph)["valid"])
        with override_settings(GROQ_API_KEYS=[], OPENROUTER_API_KEYS=[]):
            fallback = self.client.post("/api/v1/bots/magic/", {"description": "Стоматологическая клиника, запись"},
                                        HTTP_ACCEPT_LANGUAGE="ru")
        self.assertEqual(fallback.status_code, 201)
        self.assertEqual(fallback.data["source"], "template:appointment-booking")

    def test_knowledge_and_faq(self):
        bot = self.create_bot()
        source = self.client.post(f"/api/v1/bots/{bot['id']}/knowledge/text/", {
            "title": "Prices", "content": "Haircut costs 100 somoni.\n\nColoring costs 300 somoni."})
        self.assertEqual(source.data["status"], "ready")
        self.assertTrue(KnowledgeChunk.objects.filter(bot_id=bot["id"]).exists())
        self.client.post(f"/api/v1/bots/{bot['id']}/faq/bulk/", {"items": [
            {"question": "Where are you located?", "answer": "Rudaki 1"}]}, format="json")
        found = self.client.post(f"/api/v1/bots/{bot['id']}/knowledge/search/", {"query": "how much is coloring"})
        self.assertIn("Coloring", found.data["chunks"][0]["content"])
        faq = self.client.post(f"/api/v1/bots/{bot['id']}/knowledge/search/", {"query": "where located"})
        self.assertEqual(faq.data["faq"][0]["answer"], "Rudaki 1")
        from django.core.files.uploadedfile import SimpleUploadedFile

        upload = SimpleUploadedFile("info.txt", "Мы работаем без выходных.".encode(), content_type="text/plain")
        file_source = self.client.post(f"/api/v1/bots/{bot['id']}/knowledge/file/", {"file": upload},
                                       format="multipart")
        self.assertEqual(file_source.status_code, 201, file_source.content)
        bad = SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream")
        self.assertEqual(self.client.post(f"/api/v1/bots/{bot['id']}/knowledge/file/", {"file": bad},
                                          format="multipart").status_code, 400)

    def test_web_widget_conversation_leads_and_stats(self):
        bot = self.create_bot(template="lead-generation")
        self.client.patch(f"/api/v1/bots/{bot['id']}/", {"web_enabled": True, "web_settings": {"color": "#112233"}},
                          format="json")
        self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {})
        self.client.credentials()
        base = f"/api/v1/public/bots/{bot['id']}"
        config = self.client.get(f"{base}/config/")
        self.assertEqual(config.status_code, 200)
        self.assertEqual(config.data["settings"]["color"], "#112233")
        start = self.client.post(f"{base}/chat/", {"start": True}, HTTP_ORIGIN="https://customer-site.com")
        self.assertEqual(start["Access-Control-Allow-Origin"], "https://customer-site.com")
        session = start.data["session_id"]
        self.assertEqual(len(start.data["messages"]), 2)
        for text in ("Dilnoza", "1", "+992 93 555 66 77"):
            reply = self.client.post(f"{base}/chat/", {"session_id": session, "text": text})
            self.assertEqual(reply.status_code, 200, reply.content)
        self.assertIn("Dilnoza", reply.data["messages"][-1]["text"])
        lead = Lead.objects.get(bot_id=bot["id"])
        self.assertEqual(lead.data["phone"], "+992935556677")
        self.assertEqual(lead.channel, "web")
        history = self.client.get(f"{base}/chat/{session}/messages/")
        self.assertGreaterEqual(len(history.data), 8)
        stat = DailyStat.objects.get(bot_id=bot["id"])
        self.assertEqual(stat.leads, 1)
        self.assertEqual(stat.new_contacts, 1)
        self.login_as(self.user)
        report = self.client.get(f"/api/v1/analytics/bots/{bot['id']}/")
        self.assertEqual(report.data["totals"]["leads"], 1)
        overview = self.client.get("/api/v1/analytics/overview/?days=7")
        self.assertEqual(overview.data["totals"]["leads"], 1)
        csv = self.client.get(f"/api/v1/bots/{bot['id']}/export/?type=leads")
        self.assertIn("+992935556677", csv.content.decode("utf-8"))
        insights = self.client.post(f"/api/v1/analytics/bots/{bot['id']}/insights/", {"days": 7})
        self.assertEqual(insights.status_code, 200)
        self.assertIn(insights.data["insights"]["source"], ("ai", "rules"))

    def test_handoff_and_operator_reply_on_web(self):
        bot = self.create_bot(template="customer-support")
        self.client.patch(f"/api/v1/bots/{bot['id']}/", {"web_enabled": True}, format="json")
        self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {})
        base = f"/api/v1/public/bots/{bot['id']}"
        start = self.client.post(f"{base}/chat/", {"start": True})
        human = next(b for b in start.data["messages"][-1]["buttons"] if "human" in b["label"].lower())
        self.client.post(f"{base}/chat/", {"session_id": start.data["session_id"], "button": human["id"]})
        conversation = Conversation.objects.get(bot_id=bot["id"], is_test=False)
        self.assertTrue(conversation.needs_human)
        silent = self.client.post(f"{base}/chat/", {"session_id": start.data["session_id"], "text": "hello?"})
        self.assertEqual(silent.data["messages"], [])
        inbox = self.client.get(f"/api/v1/bots/{bot['id']}/conversations/?needs_human=true")
        self.assertEqual(inbox.data["count"], 1)
        reply = self.client.post(f"/api/v1/bots/{bot['id']}/conversations/{conversation.pk}/reply/", {"text": "Hi!"})
        self.assertEqual(reply.status_code, 201)
        self.assertTrue(Message.objects.filter(sender="operator", text="Hi!").exists())
        resolved = self.client.post(f"/api/v1/bots/{bot['id']}/conversations/{conversation.pk}/resolve/")
        self.assertFalse(resolved.data["needs_human"])
        notifications = self.client.get("/api/v1/notifications/")
        self.assertTrue(any(n["kind"] == "handoff" for n in notifications.data["results"]))

    @override_settings(TELEGRAM_WEBHOOK_BASE_URL="https://api.botdelus.test")
    def test_telegram_connect_webhook_and_updates(self):
        sent = []

        def fake_call(self_client, method, payload=None, timeout=20):
            sent.append((method, payload or {}))
            if method == "getMe":
                return {"id": 987654, "is_bot": True, "username": "support_test_bot", "first_name": "Support"}
            return {"message_id": len(sent)} if method.startswith("send") else True

        bot = self.create_bot(template="customer-support")
        with mock.patch("apps.bots.telegram.TelegramClient.call", fake_call):
            connected = self.client.post(f"/api/v1/bots/{bot['id']}/telegram/", {"token": TG_TOKEN})
            self.assertEqual(connected.status_code, 200, connected.content)
            self.assertEqual(connected.data["telegram"]["username"], "support_test_bot")
            self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {})
            self.assertIn("setWebhook", [m for m, _ in sent])
            webhook_call = next(p for m, p in sent if m == "setWebhook")
            self.assertTrue(webhook_call["url"].startswith("https://api.botdelus.test/webhooks/telegram/"))
            secret = webhook_call["secret_token"]
            update = {"update_id": 1001, "message": {"message_id": 1, "text": "/start", "chat": {"id": 555, "type": "private"},
                                                     "from": {"id": 555, "first_name": "Ali", "language_code": "ru"}}}
            url = f"/webhooks/telegram/{bot['id']}/"
            self.assertEqual(self.client.post(url, update, format="json").status_code, 403)
            ok = self.client.post(url, update, format="json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=secret)
            self.assertEqual(ok.status_code, 200)
            dup = self.client.post(url, update, format="json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=secret)
            self.assertTrue(dup.json().get("duplicate"))
            messages = [p for m, p in sent if m == "sendMessage"]
            self.assertEqual(len(messages), 2)
            self.assertIn("inline_keyboard", messages[-1]["reply_markup"])
            callback = messages[-1]["reply_markup"]["inline_keyboard"][2][0]["callback_data"]
            self.client.post(url, {"update_id": 1002, "callback_query": {
                "id": "cb1", "data": callback, "from": {"id": 555, "first_name": "Ali"},
                "message": {"chat": {"id": 555, "type": "private"}}}}, format="json",
                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=secret)
            self.assertIn("answerCallbackQuery", [m for m, _ in sent])
        contact = Contact.objects.get(bot_id=bot["id"], channel="telegram")
        self.assertEqual(contact.first_name, "Ali")
        self.assertEqual(Conversation.objects.get(contact=contact).current_node_id.startswith("question"), True)

    def test_permissions_and_isolation(self):
        bot = self.create_bot()
        stranger = self.make_user(email="stranger@example.com")
        self.login_as(stranger)
        self.assertEqual(self.client.get(f"/api/v1/bots/{bot['id']}/").status_code, 404)
        owner_ws = Membership.objects.get(user=self.user).workspace
        Membership.objects.create(workspace=owner_ws, user=stranger, role="viewer")
        headers = {"HTTP_X_WORKSPACE_ID": str(owner_ws.pk)}
        self.assertEqual(self.client.get(f"/api/v1/bots/{bot['id']}/", **headers).status_code, 200)
        denied = self.client.patch(f"/api/v1/bots/{bot['id']}/", {"name": "Hacked"}, format="json", **headers)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.data["error"]["code"], "workspace.insufficient_role")

    def test_plan_limits(self):
        from apps.billing.services import set_plan

        from apps.workspaces.services import ensure_personal_workspace

        workspace = ensure_personal_workspace(self.user)
        set_plan(workspace, "free")
        for i in range(3):
            self.create_bot(name=f"Bot {i}")
        response = self.client.post("/api/v1/bots/", {"name": "One too many"})
        self.assertEqual(response.status_code, 402)
        self.assertEqual(response.data["error"]["code"], "billing.limit_reached")
        subscription = self.client.get("/api/v1/billing/subscription/")
        self.assertEqual(subscription.data["usage"]["bots"]["used"], 3)
        broadcast = self.client.post(f"/api/v1/bots/{Bot.objects.first().pk}/broadcasts/", {"text": "Hi"})
        self.assertEqual(broadcast.data["error"]["code"], "billing.feature_unavailable")


class BroadcastAndStaffTests(BaseAPITest):
    @override_settings(TELEGRAM_WEBHOOK_BASE_URL="https://api.botdelus.test")
    def test_broadcast_to_telegram_subscribers(self):
        sent = []

        def fake_call(self_client, method, payload=None, timeout=20):
            sent.append((method, payload or {}))
            if method == "getMe":
                return {"id": 111222, "is_bot": True, "username": "news_bot", "first_name": "News"}
            return {"message_id": 1} if method.startswith("send") else True

        owner = self.make_user()
        self.login_as(owner)
        bot = self.client.post("/api/v1/bots/", {"name": "News", "template": "ai-assistant"}).data
        with mock.patch("apps.bots.telegram.TelegramClient.call", fake_call):
            self.client.post(f"/api/v1/bots/{bot['id']}/telegram/", {"token": TG_TOKEN})
            for chat in ("1", "2", "3"):
                Contact.objects.create(bot_id=bot["id"], channel="telegram", external_id=chat)
            Contact.objects.filter(external_id="3").update(is_blocked=True)
            with self.captureOnCommitCallbacks(execute=True):
                created = self.client.post(f"/api/v1/bots/{bot['id']}/broadcasts/", {
                    "text": "🔥 Sale **today**", "link_buttons": [{"label": "Shop", "url": "https://example.com"}]},
                    format="json")
        self.assertEqual(created.status_code, 201, created.content)
        broadcast = self.client.get(f"/api/v1/bots/{bot['id']}/broadcasts/").data["results"][0]
        self.assertEqual((broadcast["status"], broadcast["total"], broadcast["sent"]), ("done", 2, 2))
        texts = [p["text"] for m, p in sent if m == "sendMessage"]
        self.assertTrue(all("<b>today</b>" in t for t in texts))

    def test_staff_workspaces_plan_and_ai_usage(self):
        owner = self.make_user()
        self.login_as(owner)
        workspace = self.client.get("/api/v1/workspaces/current/").data
        usage = self.client.get("/api/v1/analytics/ai-usage/")
        self.assertEqual(usage.status_code, 200)
        admin = self.make_user(email="root@example.com", is_staff=True)
        self.login_as(admin)
        listing = self.client.get("/api/v1/staff/workspaces/")
        self.assertEqual(listing.status_code, 200)
        changed = self.client.post(f"/api/v1/staff/workspaces/{workspace['id']}/plan/", {"plan": "business", "days": 30})
        self.assertEqual(changed.data["plan"], "business")
        health = self.client.get("/api/v1/staff/ai/health/")
        self.assertEqual([p["provider"] for p in health.data["providers"]], ["groq", "openrouter", "gemini"])

    def test_telegram_webhook_includes_pre_checkout_and_local_poller(self):
        from unittest.mock import patch
        from django.core.management import call_command

        owner = self.make_user()
        self.login_as(owner)
        bot = self.client.post("/api/v1/bots/", {"name": "PollBot", "template": "customer-support"}).data
        self.client.post(f"/api/v1/bots/{bot['id']}/publish/")

        calls = []

        def fake_call(self, method, payload=None, timeout=20):
            calls.append((method, payload or {}))
            if method == "getMe":
                return {"id": 998877, "is_bot": True, "username": "poll_test_bot"}
            if method == "getUpdates":
                return [
                    {"update_id": 101, "message": {"message_id": 1, "from": {"id": 555, "first_name": "Ali"},
                                                   "chat": {"id": 555, "type": "private"}, "text": "/start"}},
                    {"update_id": 101, "message": {"message_id": 1, "from": {"id": 555, "first_name": "Ali"},
                                                   "chat": {"id": 555, "type": "private"}, "text": "/start"}},
                ]
            return True

        with patch("apps.bots.telegram.TelegramClient.call", fake_call):
            with self.settings(TELEGRAM_WEBHOOK_BASE_URL="https://api.example.com"):
                res = self.client.post(f"/api/v1/bots/{bot['id']}/telegram/",
                                       {"token": "998877:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi"})
                self.assertEqual(res.status_code, 200)
                wh = [p for m, p in calls if m == "setWebhook"][0]
                self.assertIn("pre_checkout_query", wh["allowed_updates"])
            calls.clear()
            with self.settings(TELEGRAM_WEBHOOK_BASE_URL="http://localhost:8000"):
                call_command("run_telegram_bots", "--once")
                sent_texts = [p["text"] for m, p in calls if m == "sendMessage"]
                self.assertGreaterEqual(len(sent_texts), 1)
                from apps.runtime.models import ProcessedUpdate

                self.assertEqual(ProcessedUpdate.objects.filter(bot_id=bot["id"], update_id=101).count(), 1)
