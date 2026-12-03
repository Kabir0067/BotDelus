"""Telegram command menu and bot descriptions."""
from unittest import mock

from django.test import override_settings

from .base import BaseAPITest

TOKEN = "7012345678:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw9"


class TelegramProfileTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.login_as(self.make_user())
        self.bot = self.client.post("/api/v1/bots/", {"name": "Shop", "template": "customer-support"}).data
        self.url = f"/api/v1/bots/{self.bot['id']}/telegram/profile/"

    def test_suggestions_and_validation(self):
        data = self.client.get(self.url).data
        self.assertEqual([c["command"] for c in data["suggested"]][:2], ["start", "menu"])
        self.assertFalse(data["connected"])
        bad = self.client.put(self.url, {"commands": [{"command": "Hello World", "description": "x"}]}, format="json")
        self.assertEqual(bad.status_code, 400)
        no_text = self.client.put(self.url, {"commands": [{"command": "help", "description": ""}]}, format="json")
        self.assertEqual(no_text.status_code, 400)
        saved = self.client.put(self.url, {"commands": [{"command": "/Help", "description": "Как это работает"}],
                                           "description": "Я помогу выбрать товар", "short_description": "Магазин 24/7"},
                                format="json").data
        self.assertEqual(saved["commands"], [{"command": "help", "description": "Как это работает"}])
        self.assertIsNone(saved["sync"]["ok"])  # not connected yet — saved, synced later on connect

    @override_settings(TELEGRAM_WEBHOOK_BASE_URL="https://api.botdelus.test")
    def test_profile_is_pushed_to_telegram(self):
        calls = []

        def fake_call(self_client, method, payload=None, timeout=20):
            calls.append((method, payload or {}))
            if method == "getMe":
                return {"id": 70123456, "is_bot": True, "username": "shop_bot", "first_name": "Shop"}
            return True

        with mock.patch("apps.bots.telegram.TelegramClient.call", fake_call):
            self.client.post(f"/api/v1/bots/{self.bot['id']}/telegram/", {"token": TOKEN})
            result = self.client.put(self.url, {"commands": [{"command": "price", "description": "Цены"}],
                                                "description": "Бот магазина", "short_description": "Магазин"},
                                     format="json").data
        self.assertTrue(result["sync"]["ok"], result)
        sent = dict(calls)
        self.assertEqual(sent["setMyCommands"]["commands"], [{"command": "price", "description": "Цены"}])
        self.assertEqual(sent["setMyDescription"]["description"], "Бот магазина")
        self.assertEqual(sent["setMyShortDescription"]["short_description"], "Магазин")
