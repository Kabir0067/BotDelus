"""Gemini provider, quota handling that survives restarts, and vision-capable routing."""
import httpx
from django.test import override_settings

from apps.ai.catalog import estimate_score, invalidate_candidates, sync_gemini
from apps.ai.clients import classify_error
from apps.ai.models import AIModel
from apps.ai.router import ranked_candidates, router

from .base import BaseAPITest, chat_response

GEMINI = {"GEMINI_API_KEYS": ["AIza-test"], "GROQ_API_KEYS": [], "OPENROUTER_API_KEYS": []}
QUOTA_ZERO = ('{"error": {"code": 429, "message": "You exceeded your current quota. Quota exceeded for metric: '
              'generate_content_free_tier_requests, limit: 0, model: gemini-pro", "status": "RESOURCE_EXHAUSTED"}}')


class GeminiTests(BaseAPITest):
    def test_gemini_quota_errors_are_understood(self):
        err = classify_error(429, QUOTA_ZERO)
        self.assertEqual((err.kind, err.cooldown), ("rate_limit", 12 * 3600))
        per_minute = classify_error(429, '{"error": {"message": "quota PerMinute", "details": [{"retryDelay": "37s"}]}}')
        self.assertEqual(per_minute.cooldown, 37)

    def test_version_aware_scores(self):
        self.assertGreater(estimate_score("gemini-3.8-flash")[0], estimate_score("gemini-3.5-flash")[0])
        self.assertGreater(estimate_score("gemini-3.8-flash")[0], estimate_score("gemini-3.8-flash-lite")[0])
        self.assertGreater(estimate_score("gemini-pro-latest")[0], estimate_score("gemini-flash-latest")[0])

    @override_settings(**GEMINI)
    def test_sync_keeps_only_chat_models_and_never_resurrects_retired_ones(self):
        listing = {"data": [{"id": f"models/{m}"} for m in (
            "gemini-3.8-flash", "gemini-3.8-flash-tts", "gemini-3.1-flash-image", "gemini-embedding-2",
            "gemini-3.5-flash-lite", "gemma-4-31b-it", "lyria-3.5", "gemini-3.8-live")]}
        self.mock_ai(lambda call: httpx.Response(200, json=listing))
        sync_gemini()
        names = set(AIModel.objects.filter(provider="gemini", is_available=True).values_list("model_id", flat=True))
        self.assertEqual(names, {"gemini-3.8-flash", "gemini-3.5-flash-lite", "gemma-4-31b-it"})
        self.assertTrue(AIModel.objects.filter(provider="gemini", supports_vision=False).count() == 0)

        from django.utils import timezone
        AIModel.objects.filter(model_id="gemini-3.8-flash").update(is_available=False, last_error="not_found: gone",
                                                                    last_failure_at=timezone.now())
        sync_gemini()
        self.assertFalse(AIModel.objects.get(model_id="gemini-3.8-flash").is_available)

    @override_settings(**GEMINI)
    def test_out_of_quota_model_is_blocked_in_the_database_and_next_model_answers(self):
        AIModel.objects.all().delete()
        for model_id, score in (("gemini-pro-latest", 90), ("gemini-3.8-flash", 87)):
            AIModel.objects.create(provider="gemini", model_id=model_id, score=score, speed=60, supports_vision=True,
                                   context_window=1_000_000)
        invalidate_candidates()

        def responder(call):
            if call["model"] == "gemini-pro-latest":
                return httpx.Response(429, text=QUOTA_ZERO)
            return chat_response("Привет!")

        self.mock_ai(responder)
        result = router.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(result.model, "gemini-3.8-flash")
        self.assertIsNotNone(AIModel.objects.get(model_id="gemini-pro-latest").blocked_until)
        invalidate_candidates()
        self.assertEqual([c.model_id for c in ranked_candidates()], ["gemini-3.8-flash"])  # skipped after restart too

    @override_settings(GEMINI_API_KEYS=["AIza-test"], GROQ_API_KEYS=["gsk-test"], OPENROUTER_API_KEYS=[])
    def test_vision_requests_only_use_models_that_see_images(self):
        AIModel.objects.all().delete()
        AIModel.objects.create(provider="groq", model_id="text-only-big", score=95, speed=90, context_window=131072)
        AIModel.objects.create(provider="gemini", model_id="gemini-3.8-flash", score=87, speed=85,
                               context_window=1_000_000, supports_vision=True)
        invalidate_candidates()
        self.assertEqual([c.model_id for c in ranked_candidates(vision=True)], ["gemini-3.8-flash"])
        mock = self.mock_ai(lambda call: chat_response('{"amount": 150}'))
        image = {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}}
        result = router.complete([{"role": "user", "content": [{"type": "text", "text": "read"}, image]}], vision=True)
        self.assertEqual(result.model, "gemini-3.8-flash")
        self.assertEqual(mock.calls[0]["body"]["messages"][0]["content"][1]["type"], "image_url")

    @override_settings(GEMINI_API_KEYS=[], GROQ_API_KEYS=["gsk-test"], OPENROUTER_API_KEYS=[])
    def test_reasoning_models_receive_token_headroom(self):
        AIModel.objects.all().delete()
        AIModel.objects.create(provider="groq", model_id="openai/gpt-oss-120b", score=88, speed=88, context_window=131072)
        invalidate_candidates()
        mock = self.mock_ai(lambda call: chat_response("OK"))
        result = router.complete([{"role": "user", "content": "hi"}], max_tokens=20)
        self.assertEqual(result.text, "OK")
        self.assertGreaterEqual(mock.calls[0]["body"]["max_tokens"], 1024)
