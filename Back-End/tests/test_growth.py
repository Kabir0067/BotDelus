"""Any-bot spec types, industry templates, typo-tolerant answers and the one-click demo."""
from django.core.management import call_command
from django.test import override_settings

from apps.ai.builder import compile_spec, normalize_spec
from apps.analytics.models import DailyStat
from apps.bots.models import Bot, Contact, FAQEntry, Lead
from apps.flows.templates import TEMPLATES, template_graph
from apps.flows.validator import validate_graph
from apps.runtime.models import Conversation

from .base import BaseAPITest


class SpecTypesAndTemplatesTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()
        self.login_as(self.user)

    def play(self, bot_id, **payload):
        response = self.client.post(f"/api/v1/bots/{bot_id}/playground/", payload, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.data

    def test_every_template_is_valid_in_both_languages(self):
        self.assertGreaterEqual(len(TEMPLATES), 19)
        for template in TEMPLATES:
            for lang in ("en", "ru"):
                graph = template_graph(template["slug"], lang)
                ids = [e["id"] for e in graph["edges"]]
                self.assertEqual(len(ids), len(set(ids)), (template["slug"], "duplicate edges"))
                report = validate_graph(graph, lang)
                self.assertTrue(report["valid"], (template["slug"], lang, report["errors"][:2]))
                self.assertFalse(report["warnings"], (template["slug"], lang, report["warnings"][:2]))

    def test_catalog_booking_and_quiz_compile_to_valid_flows(self):
        spec = normalize_spec({"name": "Shop", "menu": [
            {"label": "🛍 Catalog", "type": "catalog", "checkout": "lead",
             "products": [{"name": "Cappuccino", "price": 25, "currency": "TJS"}, {"name": "Latte"}]},
            {"label": "⭐ Tickets", "type": "catalog", "checkout": "payment", "products": [{"name": "VIP", "price": 500}]},
            {"label": "📅 Book", "type": "booking", "services": ["Haircut", "Manicure"]},
            {"label": "🧩 Quiz", "type": "quiz", "questions": [{"question": "Budget?", "options": ["Low", "High"]}]},
            {"label": "Broken quiz", "type": "quiz", "questions": [{"question": "Only one option", "options": ["A"]}]},
        ]}, "en")
        self.assertEqual([i["type"] for i in spec["menu"]], ["catalog", "catalog", "booking", "quiz", "lead"])
        graph = compile_spec(spec, "en")
        report = validate_graph(graph, "en")
        self.assertTrue(report["valid"], report["errors"])
        kinds = [n["type"] for n in graph["nodes"]]
        self.assertIn("payment", kinds)
        self.assertIn("set_variable", kinds)

    def test_quiz_template_collects_a_qualified_lead(self):
        bot = self.client.post("/api/v1/bots/", {"name": "Realty", "template": "real-estate", "language": "en"}).data
        self.assertTrue(FAQEntry.objects.filter(bot_id=bot["id"]).exists() or Bot.objects.get(pk=bot["id"]).system_prompt)
        state = self.play(bot["id"], reset=True)
        menu = state["messages"][-1]["buttons"]
        state = self.play(bot["id"], button=menu[0]["id"])  # 🔎 Find a property → quiz
        # people type answers loosely: lower case, a plain hyphen instead of "–", a phrase around the option
        for answer in ("buy", "2", "$50-100k", "Alex", "+992901234567"):
            state = self.play(bot["id"], text=answer)
        lead = next(step["info"] for step in state["trace"] if "test lead" in (step.get("info") or ""))
        self.assertIn("'answer_1': 'Buy'", lead)
        self.assertIn("'answer_3': '$50–100k'", lead)
        self.assertIn("'name': 'Alex'", lead)
        self.assertFalse(Lead.objects.filter(bot_id=bot["id"]).exists())  # the playground never pollutes real data

    def test_catalog_order_records_the_chosen_product(self):
        bot = self.client.post("/api/v1/bots/", {"name": "Flowers", "template": "flower-shop", "language": "en"}).data
        state = self.play(bot["id"], reset=True)
        catalog_button = state["messages"][-1]["buttons"][0]
        state = self.play(bot["id"], button=catalog_button["id"])
        product = state["messages"][-1]["buttons"][1]
        state = self.play(bot["id"], button=product["id"])
        for answer in ("Mia", "+992901112233"):
            state = self.play(bot["id"], text=answer)
        lead = next(step["info"] for step in state["trace"] if "test lead" in (step.get("info") or ""))
        self.assertIn("'product': 'Spring tulips'", lead)
        self.assertIn("'name': 'Mia'", lead)

    def test_typos_still_find_faq_answers(self):
        bot = self.client.post("/api/v1/bots/", {"name": "Cafe", "template": "restaurant", "language": "ru"}).data
        self.client.post(f"/api/v1/bots/{bot['id']}/faq/", {"question": "Во сколько вы открываетесь?",
                                                             "answer": "С 8:00 до 22:00"}, format="json")
        self.client.post(f"/api/v1/bots/{bot['id']}/faq/", {"question": "Есть ли доставка?",
                                                             "answer": "Да, по всему городу"}, format="json")
        found = self.client.post(f"/api/v1/bots/{bot['id']}/knowledge/search/", {"query": "во скока открываетес"},
                                 format="json").data
        self.assertTrue(found["faq"], found)
        self.assertEqual(found["faq"][0]["answer"], "С 8:00 до 22:00")
        found = self.client.post(f"/api/v1/bots/{bot['id']}/knowledge/search/", {"query": "достовка есть?"},
                                 format="json").data
        self.assertEqual(found["faq"][0]["answer"], "Да, по всему городу")


class DemoTests(BaseAPITest):
    @override_settings(DEMO_MODE_ENABLED=True)
    def test_one_click_demo_account_is_full_of_live_data(self):
        self.assertTrue(self.client.get("/api/v1/auth/demo/").data["enabled"])
        response = self.client.post("/api/v1/auth/demo/", HTTP_ACCEPT_LANGUAGE="ru")
        self.assertEqual(response.status_code, 201, response.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['tokens']['access']}")
        bots = self.client.get("/api/v1/bots/").data["results"]
        self.assertEqual(len(bots), 3)
        self.assertTrue(all(b["status"] == "active" for b in bots))
        overview = self.client.get("/api/v1/analytics/overview/", {"days": 30}).data
        self.assertGreater(overview["totals"]["messages_in"], 500)
        self.assertTrue(0 < overview["change_percent"]["messages_in"] < 150)  # believable growth, not +4800%
        usage = self.client.get("/api/v1/billing/subscription/").data["usage"]
        self.assertGreater(usage["messages"]["used"], 0)
        self.assertTrue(self.client.get(f"/api/v1/bots/{bots[0]['id']}/leads/").data["count"] > 0)
        inbox = self.client.get(f"/api/v1/bots/{bots[0]['id']}/conversations/").data
        self.assertGreater(inbox["count"], 10)
        analytics = self.client.get(f"/api/v1/analytics/bots/{bots[0]['id']}/", {"days": 30}).data
        self.assertTrue(analytics["top_questions"])

    @override_settings(DEMO_MODE_ENABLED=False)
    def test_demo_can_be_disabled(self):
        self.assertFalse(self.client.get("/api/v1/auth/demo/").data["enabled"])
        self.assertEqual(self.client.post("/api/v1/auth/demo/").status_code, 404)

    def test_seed_demo_command_fills_a_real_account(self):
        user = self.make_user(email="boss@example.com")
        call_command("seed_demo", email="boss@example.com", language="en", days=14)
        self.assertEqual(Bot.objects.filter(created_by=user).count(), 3)
        self.assertTrue(Contact.objects.filter(bot__created_by=user).count() > 50)
        self.assertTrue(Conversation.objects.filter(bot__created_by=user, needs_human=True).exists()
                        or Conversation.objects.filter(bot__created_by=user).count() > 50)
        self.assertEqual(DailyStat.objects.filter(bot__created_by=user).count(), 3 * 29)  # 2 × 14 days + today


class ChoiceMatchingTests(BaseAPITest):
    def test_loose_answers_are_understood(self):
        from apps.runtime.engine import match_choice

        options = ["Buy", "Rent", "$50–100k", "🍕 Pizza", "1–3 года", "3+ года"]
        self.assertEqual(match_choice("RENT", options), (True, "Rent"))
        self.assertEqual(match_choice("$50-100k", options), (True, "$50–100k"))
        self.assertEqual(match_choice("pizza", options), (True, "🍕 Pizza"))
        self.assertEqual(match_choice("I want to buy", options), (True, "Buy"))
        self.assertEqual(match_choice("2", options), (True, "Rent"))
        self.assertEqual(match_choice("1-3 года", options), (True, "1–3 года"))
        self.assertEqual(match_choice("something else", options), (False, ""))
        self.assertEqual(match_choice("2", ["1", "2", "3"]), (True, "2"))
