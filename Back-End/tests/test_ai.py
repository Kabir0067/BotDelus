import httpx
from django.test import override_settings

from apps.ai import catalog
from apps.ai.models import AIModel, AIRequestLog
from apps.ai.router import AIUnavailableError, ranked_candidates, router
from apps.ai.services import json_validator, run_completion

from .base import BaseAPITest, chat_response

KEYS = {"GROQ_API_KEYS": ["gsk_one", "gsk_two"], "OPENROUTER_API_KEYS": ["sk-or-one"]}


@override_settings(**KEYS)
class RouterTests(BaseAPITest):
    def test_candidates_are_ranked_by_strength_across_providers(self):
        ranked = ranked_candidates()
        self.assertGreater(len(ranked), 10)
        from apps.ai.router import PROVIDER_BONUS

        scores = [c.score + PROVIDER_BONUS.get(c.provider, 0) for c in ranked]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual({c.provider for c in ranked}, {"groq", "openrouter"})

    def test_fallback_rate_limit_key_rotation_and_retired_model(self):
        top, second, third = [c.model_id for c in ranked_candidates()[:3]]

        def responder(call):
            if call["model"] == top:
                return chat_response("Rate limit reached for model", 429, {"retry-after": "30"})
            if call["model"] == second:
                return httpx.Response(404, json={"error": {"message": "The model has been decommissioned",
                                                           "code": "model_not_found"}})
            return chat_response("Привет! Я BotDelus AI.")

        mock = self.mock_ai(responder)
        result = router.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(result.text, "Привет! Я BotDelus AI.")
        self.assertEqual(result.model, third)
        self.assertEqual(mock.models[:2], [top, top])  # both keys of the rate-limited model were tried
        self.assertNotEqual(mock.calls[0]["auth"], mock.calls[1]["auth"])
        self.assertEqual([t["outcome"] for t in result.trace][-1], "ok")
        retired = AIModel.objects.get(model_id=second)
        self.assertFalse(retired.is_available)
        self.assertGreaterEqual(AIModel.objects.get(model_id=third).success_count, 1)

        mock.calls.clear()
        router.complete([{"role": "user", "content": "again"}])
        self.assertNotIn(top, mock.models)  # cooling down
        self.assertNotIn(second, mock.models)  # retired

    def test_server_errors_and_timeouts_move_to_next_model(self):
        first = ranked_candidates()[0].model_id

        def responder(call):
            if call["model"] == first:
                raise httpx.ReadTimeout("slow")
            return chat_response("ok")

        self.mock_ai(responder)
        self.assertEqual(router.complete([{"role": "user", "content": "x"}]).text, "ok")

    def test_invalid_output_is_rejected_by_validator(self):
        first = ranked_candidates()[0].model_id

        def responder(call):
            if call["model"] == first:
                return chat_response("Sure! Here are ideas without JSON")
            return chat_response('```json\n{"ideas": [{"title": "Bot"}],}\n```')

        self.mock_ai(responder)
        result = router.complete([{"role": "user", "content": "x"}],
                                 validator=json_validator(list_key="ideas"))
        self.assertEqual(result.parsed["ideas"][0]["title"], "Bot")

    def test_reasoning_blocks_are_hidden(self):
        self.mock_ai(lambda call: chat_response("<think>secret plan</think>Final answer"))
        self.assertEqual(router.complete([{"role": "user", "content": "x"}]).text, "Final answer")

    def test_everything_down_raises_and_is_logged(self):
        self.mock_ai(lambda call: chat_response("upstream error", 503))
        with self.assertRaises(AIUnavailableError) as ctx:
            run_completion([{"role": "user", "content": "x"}], feature="test")
        self.assertTrue(ctx.exception.trace)
        self.assertTrue(AIRequestLog.objects.filter(feature="test", status="failed").exists())

    def test_streaming(self):
        def responder(call):
            assert call["body"]["stream"] is True
            body = ('data: {"choices":[{"delta":{"content":"<think>x</think>Hel"}}]}\n\n'
                    'data: {"choices":[{"delta":{"content":"lo"}}]}\n\ndata: [DONE]\n\n')
            return httpx.Response(200, content=body.encode(), headers={"content-type": "text/event-stream"})

        self.mock_ai(responder)
        events = list(router.stream([{"role": "user", "content": "x"}]))
        text = "".join(payload for kind, payload in events if kind == "delta")
        self.assertEqual(text, "Hello")
        self.assertEqual(events[-1][0], "done")


class RouterConfigTests(BaseAPITest):
    @override_settings(GROQ_API_KEYS=[], OPENROUTER_API_KEYS=[])
    def test_not_configured(self):
        with self.assertRaises(AIUnavailableError) as ctx:
            router.complete([{"role": "user", "content": "x"}])
        self.assertEqual(ctx.exception.reason, "not_configured")

    def test_strength_heuristic(self):
        big, _ = catalog.estimate_score("vendor/new-ultra-550b-a55b:free")
        small, _ = catalog.estimate_score("vendor/tiny-1.7b:free")
        self.assertGreater(big, small)

    @override_settings(**KEYS)
    def test_catalog_sync(self):
        def responder(call):
            if "groq" in call["url"]:
                return httpx.Response(200, json={"data": [
                    {"id": "whisper-large-v3", "active": True, "context_window": 448},
                    {"id": "openai/gpt-oss-120b", "active": True, "context_window": 131072},
                    {"id": "brand-new/super-model-400b", "active": True, "context_window": 131072},
                ]})
            return httpx.Response(200, json={"data": [
                {"id": "vendor/fresh-70b:free", "context_length": 128000, "pricing": {"prompt": "0", "completion": "0"},
                 "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
                {"id": "vendor/paid-model", "pricing": {"prompt": "0.000001", "completion": "0.000002"},
                 "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
                {"id": "google/lyria-3-pro-preview", "pricing": {"prompt": "0", "completion": "0"},
                 "architecture": {"input_modalities": ["text"], "output_modalities": ["text", "audio"]}},
            ]})

        self.mock_ai(responder)
        result = catalog.sync_all()
        self.assertEqual(result["groq"]["added"], 1)
        self.assertTrue(AIModel.objects.filter(model_id="brand-new/super-model-400b", is_available=True).exists())
        self.assertFalse(AIModel.objects.filter(model_id="whisper-large-v3").exists())
        self.assertTrue(AIModel.objects.filter(model_id="vendor/fresh-70b:free").exists())
        self.assertFalse(AIModel.objects.filter(model_id__in=["vendor/paid-model", "google/lyria-3-pro-preview"]).exists())
        self.assertFalse(AIModel.objects.get(model_id="llama-3.1-8b-instant").is_available)


@override_settings(**KEYS)
class AIStudioAPITests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()
        self.login_as(self.user)

    def test_assistant_answers_in_conversation_language(self):
        mock = self.mock_ai(lambda call: chat_response("Откройте @BotFather и отправьте /newbot."))
        thread = self.client.post("/api/v1/ai/assistant/threads/", {"mode": "guide", "language": "ru"}).data
        response = self.client.post(f"/api/v1/ai/assistant/threads/{thread['id']}/messages/",
                                    {"content": "Как подключить Telegram?"})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("BotFather", response.data["answer"]["content"])
        system_prompt = mock.calls[0]["body"]["messages"][0]["content"]
        self.assertIn("только на русском", system_prompt)
        self.assertTrue(response.data["answer"]["suggestions"])
        history = self.client.get(f"/api/v1/ai/assistant/threads/{thread['id']}/messages/")
        self.assertEqual(len(history.data), 2)

    @override_settings(GROQ_API_KEYS=[], OPENROUTER_API_KEYS=[])
    def test_assistant_offline_fallback(self):
        response = self.client.post("/api/v1/ai/assistant/ask/", {"content": "How to connect telegram token?"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["answer"]["is_fallback"])
        self.assertIn("BotFather", response.data["answer"]["content"])

    def test_assistant_streaming_endpoint(self):
        body = 'data: {"choices":[{"delta":{"content":"Hi there"}}]}\n\ndata: [DONE]\n\n'
        self.mock_ai(lambda call: httpx.Response(200, content=body.encode()))
        thread = self.client.post("/api/v1/ai/assistant/threads/", {"mode": "guide"}).data
        response = self.client.post(f"/api/v1/ai/assistant/threads/{thread['id']}/messages/",
                                    {"content": "hello", "stream": True})
        payload = b"".join(response.streaming_content).decode()
        self.assertIn("event: delta", payload)
        self.assertIn("event: done", payload)

    def test_ideas_generation_and_fallback(self):
        self.mock_ai(lambda call: chat_response(
            '{"ideas": [{"title": "Coffee Buddy", "summary": "Orders", "features": ["menu"], '
            '"template": "restaurant", "difficulty": "easy"}]}'))
        response = self.client.post("/api/v1/ai/ideas/", {"industry": "coffee shop", "count": 1})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.data["source"], "ai")
        self.assertEqual(response.data["ideas"][0]["template"], "restaurant")
        with override_settings(GROQ_API_KEYS=[], OPENROUTER_API_KEYS=[]):
            offline = self.client.post("/api/v1/ai/ideas/", {"industry": "ресторан", "count": 2},
                                       HTTP_ACCEPT_LANGUAGE="ru")
        self.assertEqual(offline.data["source"], "fallback")
        self.assertEqual(offline.data["ideas"][0]["template"], "restaurant")

    def test_text_tool_and_unavailable_error(self):
        self.mock_ai(lambda call: chat_response('"Добро пожаловать!"'))
        ok = self.client.post("/api/v1/ai/tools/text/", {"action": "translate", "text": "Welcome!"})
        self.assertEqual(ok.data["result"], "Добро пожаловать!")
        with override_settings(GROQ_API_KEYS=[], OPENROUTER_API_KEYS=[]):
            fail = self.client.post("/api/v1/ai/tools/text/", {"action": "improve", "text": "hi"})
        self.assertEqual(fail.status_code, 503)
        self.assertEqual(fail.data["error"]["code"], "ai.not_configured")

    def test_own_key_credentials(self):
        response = self.client.post("/api/v1/ai/credentials/", {"provider": "openai", "name": "My OpenAI",
                                                                "api_key": "sk-test-1234567890", "default_model": "gpt-x"})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertNotIn("api_key", response.data)
        self.assertTrue(response.data["masked_key"].endswith("7890"))
        self.mock_ai(lambda call: chat_response("OK"))
        test = self.client.post(f"/api/v1/ai/credentials/{response.data['id']}/test/", {})
        self.assertTrue(test.data["ok"], test.data)
        private = self.client.post("/api/v1/ai/credentials/", {"provider": "custom", "name": "x", "api_key": "k",
                                                               "base_url": "https://127.0.0.1/v1"})
        self.assertEqual(private.status_code, 400)
