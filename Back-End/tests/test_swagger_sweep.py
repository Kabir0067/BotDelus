"""Call every operation of the OpenAPI schema like Swagger "Try it out" does and assert nothing crashes."""
import re

import httpx
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from apps.academy.models import Lesson
from apps.ai.models import AICredential, AIModel, AssistantMessage, AssistantThread, IdeaSession
from apps.bots.models import Contact, FAQEntry, Lead
from apps.notifications.models import Notification
from apps.runtime.models import Broadcast, Conversation
from apps.workspaces.models import APIKey, Invitation, Membership

from .base import BaseAPITest

ORDER = {"get": 0, "post": 1, "put": 1, "patch": 2, "delete": 3}


@override_settings(GROQ_API_KEYS=[], OPENROUTER_API_KEYS=[], TELEGRAM_WEBHOOK_BASE_URL="")
class SwaggerSweepTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.mock_ai(lambda call: httpx.Response(503, json={"error": "offline in tests"}))  # no real network
        self.owner = self.make_user(is_staff=True, is_superuser=True)
        self.login_as(self.owner)
        ws = self.client.get("/api/v1/workspaces/current/").data
        self.workspace_id = ws["id"]
        bot = self.client.post("/api/v1/bots/", {"name": "Sweep", "template": "customer-support"}).data
        self.client.patch(f"/api/v1/bots/{bot['id']}/", {"web_enabled": True}, format="json")
        self.client.post(f"/api/v1/bots/{bot['id']}/publish/", {})
        source = self.client.post(f"/api/v1/bots/{bot['id']}/knowledge/text/", {"title": "T", "content": "Hello world"}).data
        faq = FAQEntry.objects.create(bot_id=bot["id"], question="Q?", answer="A")
        chat = self.client.post(f"/api/v1/public/bots/{bot['id']}/chat/", {"start": True}).data
        contact = Contact.objects.get(bot_id=bot["id"], channel="web")
        conversation = Conversation.objects.get(bot_id=bot["id"], is_test=False)
        lead = Lead.objects.create(bot_id=bot["id"], contact=contact, data={"name": "X"})
        mate = self.make_user(email="mate@example.com")
        membership = Membership.objects.create(workspace_id=self.workspace_id, user=mate, role="editor")
        invitation = self.client.post(f"/api/v1/workspaces/{self.workspace_id}/invitations/",
                                      {"email": "new@example.com"}).data
        key = self.client.post(f"/api/v1/workspaces/{self.workspace_id}/api-keys/", {"name": "k"}).data
        thread = AssistantThread.objects.create(user=self.owner, workspace_id=self.workspace_id)
        message = AssistantMessage.objects.create(thread=thread, role="assistant", content="hi")
        idea = IdeaSession.objects.create(user=self.owner, workspace_id=self.workspace_id,
                                          ideas=[{"title": "x", "summary": "", "template": "restaurant"}])
        credential = AICredential(workspace_id=self.workspace_id, provider="openai", name="c", default_model="m")
        credential.set_api_key("sk-test")
        credential.save()
        broadcast = Broadcast.objects.create(bot_id=bot["id"], text="hi")
        notification = Notification.objects.create(user=self.owner, title={"en": "t"})
        lesson = Lesson.objects.first()
        self.ids = {
            "bot_id": bot["id"], "workspace_id": self.workspace_id, "membership_id": membership.pk,
            "invitation_id": invitation["id"], "key_id": key["id"],
            "token": Invitation.objects.get(pk=invitation["id"]).token, "thread_id": thread.pk,
            "message_id": message.pk, "idea_id": idea.pk, "credential_id": credential.pk,
            "source_id": source["id"], "faq_id": faq.pk, "contact_id": contact.pk, "lead_id": lead.pk,
            "conversation_id": conversation.pk, "broadcast_id": broadcast.pk, "number": 1,
            "lesson_id": lesson.pk, "user_id": mate.pk, "model_pk": AIModel.objects.first().pk,
            "session_id": chat["session_id"], "pk": notification.pk, "id": notification.pk,
        }
        from apps.billing.models import Invoice, Plan
        from apps.channels.models import ChannelConnection
        from apps.integrations.models import Integration
        from apps.runtime.models import Attachment, Order

        order = Order.objects.create(bot_id=bot["id"], contact=contact, channel="web", title="T", amount=5,
                                     currency="XTR", minor_amount=5, payload="sweep-payload")
        sequence = self.client.post(f"/api/v1/bots/{bot['id']}/sequences/",
                                    {"name": "S", "steps": [{"delay_minutes": 1, "text": "hi"}]}, format="json").data
        attachment = Attachment.objects.create(bot_id=bot["id"], contact=contact, channel="web", kind="photo")
        channel = ChannelConnection(bot_id=bot["id"], kind="whatsapp", external_id="123")
        channel.set_access_token("token")
        channel.save()
        integration = Integration(workspace_id=self.workspace_id, kind="bitrix24", name="B",
                                  events=["lead.created"])
        integration.set_secrets({"webhook_url": "https://example.bitrix24.ru/rest/1/x/"})
        integration.save()
        invoice = Invoice.objects.create(number="BD-SWEEP", workspace_id=self.workspace_id,
                                         plan=Plan.objects.get(code="pro"), amount=19)
        from apps.wallet.models import TopUpRequest
        from apps.wallet.services import get_wallet

        topup = TopUpRequest.objects.create(wallet=get_wallet(self.owner), amount=50, receipt_hash="sweep-hash",
                                            status=TopUpRequest.Status.REVIEW)
        self.ids.update({"order_id": order.pk, "sequence_id": sequence["id"], "attachment_id": attachment.pk,
                         "channel_id": channel.pk, "integration_id": integration.pk, "invoice_id": invoice.pk,
                         "topup_id": topup.pk})
        self.assertTrue(APIKey.objects.exists())

    def fill(self, path: str) -> str:
        def repl(match):
            name = match.group(1)
            if name == "slug":
                return "customer-support" if "/flows/" in path else "botdelus-basics"
            return str(self.ids[name])

        return re.sub(r"{(\w+)}", repl, path)

    def test_every_operation_answers_without_server_error(self):
        schema = self.client.get("/api/schema/", HTTP_ACCEPT="application/json").json()
        operations = sorted(
            ((method, path) for path, item in schema["paths"].items() for method in item if method in ORDER),
            key=lambda op: (ORDER[op[0]], op[1]),
        )
        self.assertGreaterEqual(len(operations), 150)
        failures = []
        for method, path in operations:
            url = self.fill(path)
            if path.endswith("/knowledge/file/"):
                payload = {"file": SimpleUploadedFile("a.txt", b"text"), "title": "f"}
                kwargs = {"format": "multipart"}
            else:
                payload, kwargs = {}, {"format": "json"}
            try:
                response = getattr(self.client, method)(url, payload, **kwargs) if method != "get" \
                    else self.client.get(url)
                if response.status_code >= 500:
                    failures.append(f"{method.upper()} {path} -> {response.status_code}")
                elif response.status_code >= 400 and "error" not in getattr(response, "data", {"error": 1}):
                    failures.append(f"{method.upper()} {path} -> {response.status_code} without error body")
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{method.upper()} {path} -> {exc.__class__.__name__}: {exc}")
            self.owner.refresh_from_db()
            self.login_as(self.owner)  # some calls revoke sessions (logout-all, password change)
        self.assertEqual(failures, [], "\n".join(failures))
