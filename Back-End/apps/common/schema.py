"""OpenAPI (Swagger) customisation: auth schemes, global headers, tag groups."""
from __future__ import annotations

from django.conf import settings
from drf_spectacular.extensions import OpenApiAuthenticationExtension

HTTP_METHODS = {"get", "post", "put", "patch", "delete"}
NO_WORKSPACE_PREFIXES = ("/api/v1/auth/", "/api/v1/public/", "/api/v1/meta/", "/api/v1/staff/",
                         "/api/v1/academy/", "/api/v1/notifications/", "/api/v1/invitations/")


class BotDelusJWTScheme(OpenApiAuthenticationExtension):
    target_class = "apps.accounts.authentication.BotDelusJWTAuthentication"
    name = "jwtAuth"
    priority = 1

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Paste the `access` token from login / verify-email / Google sign-in.",
        }


class APIKeyScheme(OpenApiAuthenticationExtension):
    target_class = "apps.workspaces.authentication.APIKeyAuthentication"
    name = "apiKeyAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key",
            "description": "Workspace API key (`bg_...`) for server-to-server integrations.",
        }


ACCEPT_LANGUAGE = {
    "name": "Accept-Language",
    "in": "header",
    "required": False,
    "description": "Response language / Язык ответа",
    "schema": {"type": "string", "enum": ["en", "ru"], "default": "en"},
}
WORKSPACE_HEADER = {
    "name": "X-Workspace-Id",
    "in": "header",
    "required": False,
    "description": "Active workspace UUID (defaults to your first workspace).",
    "schema": {"type": "string", "format": "uuid"},
}


def postprocess_schema(result, generator, request, public):
    for path, operations in result.get("paths", {}).items():
        for method, operation in operations.items():
            if method not in HTTP_METHODS:
                continue
            params = operation.setdefault("parameters", [])
            names = {(p.get("name"), p.get("in")) for p in params}
            if ("Accept-Language", "header") not in names:
                params.append(dict(ACCEPT_LANGUAGE))
            if not path.startswith(NO_WORKSPACE_PREFIXES) and ("X-Workspace-Id", "header") not in names:
                if operation.get("security") != [{}]:
                    params.append(dict(WORKSPACE_HEADER))
    # Only the host the docs were opened from: localhost vs 127.0.0.1 are different origins, and picking the
    # "other" one in Swagger makes every "Try it out" call fail with CORS.
    server = settings.BACKEND_URL
    if request is not None:
        try:
            server = request.build_absolute_uri("/").rstrip("/")
        except Exception:  # pragma: no cover - unusual hosts
            pass
    result["servers"] = [{"url": server, "description": "Current server"}]
    result.setdefault("info", {})["contact"] = {"name": "BotDelus", "email": settings.SUPPORT_EMAIL}
    result["x-tagGroups"] = [
        {"name": "Identity", "tags": ["Auth", "Account", "Workspaces", "Billing", "Notifications"]},
        {"name": "Builder", "tags": ["Bots", "Knowledge", "Flows"]},
        {"name": "Operations", "tags": ["Runtime", "Public", "Analytics", "Integrations"]},
        {"name": "AI & Learning", "tags": ["AI Studio", "Academy"]},
        {"name": "Platform", "tags": ["Staff", "Meta"]},
    ]
    return result
