import re
from pathlib import Path

from django.core import mail

from apps.common.messages import MESSAGES
from apps.workspaces.models import Membership

from .base import BaseAPITest

ROOT = Path(__file__).resolve().parent.parent / "apps"


class MessageCatalogTests(BaseAPITest):
    def test_every_message_key_exists_in_both_languages(self):
        keys = set()
        for path in ROOT.rglob("*.py"):
            source = path.read_text(encoding="utf-8")
            keys |= set(re.findall(r'AppError\(\s*"([a-z_]+\.[a-z_]+)"', source))
            keys |= set(re.findall(r'\bt\(\s*f?"([a-z_]+\.[a-z_{}]+)"', source))
            if path.name == "validator.py":
                keys |= {f"flow.{code}" for code in re.findall(r'c\.add\("(?:error|warning)", "([a-z_]+)"', source)}
        keys = {k for k in keys if "{" not in k}
        keys |= {f"runtime.invalid_{kind}" for kind in ("text", "number", "email", "phone", "choice")}
        missing = sorted(k for k in keys if k not in MESSAGES)
        self.assertEqual(missing, [])
        for key, langs in MESSAGES.items():
            self.assertEqual(len(langs), 3, key)
            en, ru, tg = langs
            self.assertTrue(en and ru and tg, key)
            self.assertEqual(re.findall(r"{(\w+)}", en), re.findall(r"{(\w+)}", ru), key)
            self.assertEqual(re.findall(r"{(\w+)}", en), re.findall(r"{(\w+)}", tg), key)


class PlatformTests(BaseAPITest):
    def test_health_meta_schema(self):
        self.assertEqual(self.client.get("/health/").json()["status"], "ok")
        meta = self.client.get("/api/v1/meta/", HTTP_ACCEPT_LANGUAGE="ru")
        self.assertEqual(meta.status_code, 200)
        self.assertEqual(meta["Content-Language"], "ru")
        schema = self.client.get("/api/schema/")
        self.assertEqual(schema.status_code, 200)
        self.assertEqual(self.client.get("/api/docs/").status_code, 200)

    def test_unauthenticated_error_shape(self):
        response = self.client.get("/api/v1/bots/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["error"]["code"], "auth.not_authenticated")
        self.assertIn("request_id", response.data["error"])

    def test_workspace_team_flow(self):
        owner = self.make_user()
        self.login_as(owner)
        workspace = self.client.get("/api/v1/workspaces/current/").data
        self.assertEqual(workspace["role"], "owner")
        self.assertEqual(workspace["plan"], "pro")
        invite = self.client.post(f"/api/v1/workspaces/{workspace['id']}/invitations/",
                                  {"email": "mate@example.com", "role": "editor"})
        self.assertEqual(invite.status_code, 201, invite.content)
        self.assertIn("mate@example.com", mail.outbox[-1].to)
        token = re.search(r"/invitations/([\w-]+)", mail.outbox[-1].body).group(1)
        mate = self.make_user(email="mate@example.com")
        self.login_as(mate)
        self.assertEqual(self.client.get(f"/api/v1/invitations/{token}/").data["workspace_name"], workspace["name"])
        self.assertEqual(self.client.post(f"/api/v1/invitations/{token}/accept/").status_code, 200)
        self.assertEqual(Membership.objects.get(user=mate, workspace_id=workspace["id"]).role, "editor")
        self.login_as(owner)
        key = self.client.post(f"/api/v1/workspaces/{workspace['id']}/api-keys/", {"name": "CRM"})
        self.assertEqual(key.status_code, 201)
        self.client.credentials(HTTP_X_API_KEY=key.data["key"])
        self.assertEqual(self.client.get("/api/v1/bots/").status_code, 200)
        self.login_as(owner)
        audit = self.client.get(f"/api/v1/workspaces/{workspace['id']}/audit-logs/")
        self.assertGreaterEqual(audit.data["count"], 2)

    def test_academy(self):
        self.login_as(self.make_user())
        courses = self.client.get("/api/v1/academy/courses/", HTTP_ACCEPT_LANGUAGE="ru")
        self.assertEqual(len(courses.data), 3)
        self.assertEqual(courses.data[0]["title"], "Основы BotDelus")
        detail = self.client.get(f"/api/v1/academy/courses/{courses.data[0]['slug']}/")
        lesson_id = detail.data["lessons"][0]["id"]
        lesson = self.client.get(f"/api/v1/academy/lessons/{lesson_id}/")
        self.assertTrue(lesson.data["content"].startswith("##"))
        result = self.client.post(f"/api/v1/academy/lessons/{lesson_id}/complete/", {"answers": [0, 1]}, format="json")
        self.assertTrue(result.data["passed"])
        self.assertEqual(result.data["score"], 100)
        progress = self.client.get("/api/v1/academy/progress/")
        self.assertEqual(progress.data["lessons_completed"], 1)
        self.assertEqual(progress.data["achievements"][0]["code"], "first_step")

    def test_node_catalog_templates_and_plans(self):
        self.login_as(self.make_user())
        catalog = self.client.get("/api/v1/flows/node-types/", HTTP_ACCEPT_LANGUAGE="ru")
        labels = {n["type"]: n["label"] for n in catalog.data["nodes"]}
        self.assertEqual(labels["buttons"], "Меню с кнопками")
        templates = self.client.get("/api/v1/flows/templates/")
        self.assertGreaterEqual(len(templates.data), 19)
        self.client.credentials()
        plans = self.client.get("/api/v1/billing/plans/", HTTP_ACCEPT_LANGUAGE="ru")
        self.assertEqual([p["code"] for p in plans.data], ["free", "pro", "business"])
        self.assertEqual(plans.data[0]["name"], "Бесплатный")

    def test_staff_only_endpoints(self):
        self.login_as(self.make_user())
        self.assertEqual(self.client.get("/api/v1/staff/stats/").status_code, 403)
        admin = self.make_user(email="admin@example.com", is_staff=True)
        self.login_as(admin)
        self.assertEqual(self.client.get("/api/v1/staff/stats/").status_code, 200)
        models = self.client.get("/api/v1/staff/ai/models/")
        self.assertGreater(len(models.data), 10)
        patched = self.client.patch(f"/api/v1/staff/ai/models/{models.data[0]['id']}/", {"is_enabled": False})
        self.assertFalse(patched.data["is_enabled"])
        test_mail = self.client.post("/api/v1/staff/emails/test/", {"to": "qa@example.com", "language": "ru"})
        self.assertTrue(test_mail.data["ok"])
        self.assertIn("123456", mail.outbox[-1].subject)
        topups = self.client.get("/api/v1/staff/wallet/topups/")
        self.assertEqual(topups.status_code, 200)
