"""BotDelus Architect: the agent designs, builds, connects Telegram and publishes a bot end to end."""
import json
from unittest import mock

from django.test import override_settings

from apps.ai.builder import normalize_spec
from apps.ai.models import AgentSession
from apps.bots.models import Bot, FAQEntry
from apps.flows.services import get_flow
from apps.flows.validator import validate_graph

from .base import BaseAPITest, chat_response

KEYS = {"GROQ_API_KEYS": ["gsk_test"], "OPENROUTER_API_KEYS": [], "TELEGRAM_WEBHOOK_BASE_URL": "https://api.botdelus.test"}
TOKEN = "7012345678:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw9"

SPEC = {
    "name": "Кофейня Арома",
    "description": "Бот кофейни: меню, бронь и предзаказ",
    "welcome_message": "Здравствуйте, {{first_name}}! ☕ Я бот кофейни «Арома».",
    "menu_prompt": "Чем могу помочь? 👇",
    "system_prompt": "Ты вежливый бариста кофейни «Арома».",
    "menu": [
        {"label": "☕ Меню", "type": "info", "content": "Эспрессо, капучино, латте."},
        {"label": "📅 Забронировать", "type": "lead", "content": "Спасибо! Бронь принята.", "fields": ["name", "phone", "date"]},
        {"label": "💳 Кофе с собой", "type": "payment", "title": "Капучино с собой", "amount": "150.7", "currency": "xtr",
         "content": "Большой капучино"},
        {"label": "❓ Вопросы", "type": "faq", "content": "Спросите что угодно."},
        {"label": "👩‍💼 Менеджер", "type": "handoff", "content": ""},
    ],
    "faq": [{"q": "Во сколько вы открываетесь?", "a": "С 8:00 до 22:00."}, {"q": "Есть Wi-Fi?", "a": "Да, бесплатный."}],
    "lead_success": "Спасибо! Мы скоро свяжемся.",
}


def is_agent_call(call) -> bool:
    return "BotDelus Architect" in json.dumps(call["body"].get("messages", [{}])[0], ensure_ascii=False)


class AgentAI:
    """Scripted model: answers agent turns from a queue and the magic builder with SPEC."""

    def __init__(self, plans):
        self.plans = list(plans)
        self.agent_calls = []

    def __call__(self, call):
        if is_agent_call(call):
            self.agent_calls.append(call)
            return chat_response(json.dumps(self.plans.pop(0), ensure_ascii=False))
        return chat_response(json.dumps(SPEC, ensure_ascii=False))


def fake_telegram(self_client, method, payload=None, timeout=20):
    if method == "getMe":
        return {"id": 70123456, "is_bot": True, "username": "aroma_coffee_bot", "first_name": "Aroma"}
    return True


@override_settings(**KEYS)
class AgentTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()
        self.login_as(self.user)

    def start(self, **body):
        response = self.client.post("/api/v1/ai/agent/sessions/", body, format="json", HTTP_ACCEPT_LANGUAGE="ru")
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def say(self, session_id, **body):
        response = self.client.post(f"/api/v1/ai/agent/sessions/{session_id}/messages/", body, format="json",
                                    HTTP_ACCEPT_LANGUAGE="ru")
        self.assertEqual(response.status_code, 200, response.content)
        return response.data

    def test_agent_builds_connects_and_launches_a_bot(self):
        session = self.start()
        self.assertIn("BotDelus Architect", session["messages"][0]["content"])
        self.assertEqual(len(session["messages"][0]["quick_replies"]), 4)
        self.assertFalse(session["progress"][1]["done"])

        ai = AgentAI([
            {"reply": "Отлично! Собираю бота для вашей кофейни ☕", "facts": {"business": "кофейня Арома"},
             "actions": [{"type": "build", "brief": "Кофейня Арома: меню, бронь столиков, кофе с собой за 150 звёзд"}],
             "quick_replies": []},
            {"reply": "Меняю приветствие 👌",
             "actions": [{"type": "update_spec", "changes": {"welcome_message": "Привет! ☕ Рады вас видеть в «Арома»!"}},
                         {"type": "add_faq", "items": [{"q": "Есть веганское молоко?", "a": "Да, овсяное и миндальное."}]},
                         {"type": "add_knowledge", "title": "Адрес", "content": "Душанбе, проспект Рудаки 45, 2 этаж."}],
             "quick_replies": ["Опубликуй"]},
        ])
        mock_ai = self.mock_ai(ai)
        data = self.say(session["id"], content="Кофейня в Душанбе: меню, бронь столиков и кофе с собой за 150 звёзд")
        reply = data["messages"][-1]
        self.assertEqual(reply["source"], "ai")
        build = next(card for card in reply["actions"] if card["type"] == "build")
        self.assertEqual(build["status"], "done", build)
        self.assertEqual(data["bot"]["name"], "Кофейня Арома")
        self.assertEqual(data["ask"]["field"], "telegram_token")  # autopilot asks for the token after building
        self.assertEqual(data["design"]["menu"][2]["type"], "payment")

        bot = Bot.objects.get(pk=data["bot"]["id"])
        graph = get_flow(bot).graph
        kinds = [n["type"] for n in graph["nodes"]]
        self.assertIn("payment", kinds)
        self.assertIn("handoff", kinds)
        payment = next(n for n in graph["nodes"] if n["type"] == "payment")
        self.assertEqual((payment["data"]["amount"], payment["data"]["currency"]), ("151", "XTR"))
        self.assertTrue(validate_graph(graph, "ru")["valid"])
        self.assertEqual(FAQEntry.objects.filter(bot=bot).count(), 2)
        self.assertEqual(bot.system_prompt, SPEC["system_prompt"])

        # the token goes straight to the platform: connected, published, never shown to the model
        with mock.patch("apps.bots.telegram.TelegramClient.call", fake_telegram):
            data = self.say(session["id"], secret={"field": "telegram_token", "value": TOKEN})
        reply = data["messages"][-1]
        self.assertEqual([c["type"] for c in reply["actions"]], ["telegram", "publish"])
        self.assertTrue(all(c["status"] == "done" for c in reply["actions"]), reply["actions"])
        self.assertIn("https://t.me/aroma_coffee_bot", reply["content"])
        self.assertTrue(data["bot"]["is_live"])
        self.assertTrue(all(step["done"] for step in data["progress"]))
        self.assertIsNone(data["ask"])
        self.assertEqual(len(ai.agent_calls), 1)  # secret turns are handled without the model

        data = self.say(session["id"], content="Сделай приветствие теплее и добавь адрес: Рудаки 45")
        cards = {c["type"]: c for c in data["messages"][-1]["actions"]}
        self.assertEqual(cards["update_spec"]["status"], "done")
        self.assertEqual(cards["add_faq"]["status"], "done")
        self.assertEqual(cards["add_knowledge"]["status"], "done")
        welcome = next(n for n in get_flow(bot).graph["nodes"] if n["type"] == "message")
        self.assertIn("Рады вас видеть", welcome["data"]["text"])
        self.assertNotIn(TOKEN, json.dumps([c["body"] for c in mock_ai.calls], ensure_ascii=False))

    def test_token_pasted_in_chat_is_redacted_and_connected_later(self):
        session = self.start()
        self.mock_ai(AgentAI([
            {"reply": "Токен сохранён 🔒 Расскажите о бизнесе.", "actions": []},
            {"reply": "Собираю!", "actions": [{"type": "build", "brief": "Кофейня"}]},
        ]))
        data = self.say(session["id"], content=f"вот токен {TOKEN}")
        self.assertEqual(data["messages"][-1]["actions"][0]["status"], "pending")
        self.assertIn("🔒", data["messages"][-2]["content"])
        stored = AgentSession.objects.get(pk=session["id"])
        self.assertNotIn(TOKEN, json.dumps(stored.messages, ensure_ascii=False))
        self.assertNotIn(TOKEN, json.dumps(stored.state))  # encrypted at rest

        with mock.patch("apps.bots.telegram.TelegramClient.call", fake_telegram):
            data = self.say(session["id"], content="Кофейня Арома: меню, бронь и предзаказ кофе")
        types = [(c["type"], c["status"]) for c in data["messages"][-1]["actions"]]
        self.assertIn(("build", "done"), types)
        self.assertIn(("telegram", "done"), types)  # the pending token was connected right after the build
        self.assertEqual(data["bot"]["telegram_username"], "aroma_coffee_bot")

    def test_manual_edits_are_protected_and_invalid_tokens_reported(self):
        session = self.start()
        self.mock_ai(AgentAI([
            {"reply": "Собираю", "actions": [{"type": "build", "brief": "Кофейня"}]},
            {"reply": "Меняю", "actions": [{"type": "update_spec", "changes": {"menu_prompt": "Выберите 👇"}}]},
            {"reply": "Применяю", "actions": [{"type": "update_spec", "force": True, "changes": {"menu_prompt": "Выберите 👇"}}]},
        ]))
        data = self.say(session["id"], content="Кофейня Арома с бронью столиков")
        bot_id = data["bot"]["id"]
        flow = self.client.get(f"/api/v1/bots/{bot_id}/flow/").data
        self.client.put(f"/api/v1/bots/{bot_id}/flow/", {"graph": flow["graph"], "revision": flow["revision"]}, format="json")

        data = self.say(session["id"], content="Поменяй текст меню")
        self.assertEqual(data["messages"][-1]["actions"][0]["status"], "skipped")
        data = self.say(session["id"], content="Да, применяй")
        self.assertEqual(data["messages"][-1]["actions"][0]["status"], "done")

        data = self.say(session["id"], secret={"field": "telegram_token", "value": "not-a-token"})
        card = data["messages"][-1]["actions"][0]
        self.assertEqual((card["type"], card["status"]), ("telegram", "error"))
        self.assertEqual(data["ask"]["field"], "telegram_token")

    @override_settings(GROQ_API_KEYS=[], OPENROUTER_API_KEYS=[])
    def test_offline_wizard_still_builds_and_publishes(self):
        session = self.start()
        data = self.say(session["id"], content="Привет")
        self.assertIsNone(data["bot"])
        self.assertEqual(data["messages"][-1]["source"], "offline")
        data = self.say(session["id"], content="Стоматологическая клиника: услуги, цены и запись на приём")
        self.assertIsNotNone(data["bot"])
        self.assertEqual(data["ask"]["field"], "telegram_token")
        data = self.say(session["id"], content="Пока опубликуй без Telegram")
        self.assertTrue(data["bot"]["is_live"])
        self.assertEqual(data["messages"][-1]["actions"][0]["type"], "publish")

    def test_sessions_are_private_and_can_target_existing_bot(self):
        bot = self.client.post("/api/v1/bots/", {"name": "Support", "template": "customer-support"}).data
        session = self.start(bot_id=bot["id"])
        self.assertEqual(session["bot"]["id"], bot["id"])
        self.assertIn("Support", session["messages"][0]["content"])
        listed = self.client.get("/api/v1/ai/agent/sessions/").data
        self.assertEqual(listed["results"][0]["bot_name"], "Support")

        other = self.make_user(email="other@example.com")
        self.login_as(other)
        self.assertEqual(self.client.get(f"/api/v1/ai/agent/sessions/{session['id']}/").status_code, 404)
        empty = self.client.post(f"/api/v1/ai/agent/sessions/{session['id']}/messages/", {}, format="json")
        self.assertIn(empty.status_code, (400, 404))

    def test_spec_normalization_of_payments(self):
        spec = normalize_spec({"name": "Shop", "menu": [
            {"label": "Buy", "type": "payment", "amount": "abc", "currency": "BTC", "title": "Item ⭐"},
            {"label": "Pay USD", "type": "payment", "amount": "9.999", "currency": "usd"},
        ]}, "en")
        self.assertEqual((spec["menu"][0]["amount"], spec["menu"][0]["currency"], spec["menu"][0]["title"]), (100, "XTR", "Item"))
        self.assertEqual((spec["menu"][1]["amount"], spec["menu"][1]["currency"]), (10.0, "USD"))
