from __future__ import annotations

import uuid

from django.utils import translation

from .i18n import get_request_language


class RequestContextMiddleware:
    """Attach a request id and activate the response language (en/ru)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = (request.headers.get("X-Request-ID") or "")[:64]
        request.request_id = incoming or uuid.uuid4().hex
        language = get_request_language(request)
        translation.activate(language)
        request.LANGUAGE_CODE = language
        try:
            response = self.get_response(request)
        finally:
            translation.deactivate()
        response.headers.setdefault("Content-Language", language)
        response["X-Request-ID"] = request.request_id
        return response
