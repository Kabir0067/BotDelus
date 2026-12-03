"""Unified, bilingual API error format.

Every error response looks like::

    {"error": {"code": "auth.invalid_credentials", "message": "...",
               "fields": {...} | null, "status": 400, "request_id": "..."}}
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.serializers import as_serializer_error
from rest_framework.views import exception_handler as drf_exception_handler

from .i18n import get_request_language
from .messages import t

logger = logging.getLogger("botdelus.errors")


class AppError(exceptions.APIException):
    """Raise with a message key from `apps.common.messages`; rendered in the request language."""

    status_code = status.HTTP_400_BAD_REQUEST

    def __init__(self, key: str, status_code: int | None = None, *, field: str | None = None,
                 extra: dict | None = None, **params):
        self.key = key
        self.params = params
        self.field = field
        self.extra = extra or {}
        if status_code:
            self.status_code = status_code
        super().__init__(detail=key, code=key)

    def message(self, language: str) -> str:
        return t(self.key, language, **self.params)


def _first_message(data) -> str:
    if isinstance(data, dict):
        for value in data.values():
            found = _first_message(value)
            if found:
                return found
        return ""
    if isinstance(data, (list, tuple)):
        for item in data:
            found = _first_message(item)
            if found:
                return found
        return ""
    return str(data) if data is not None else ""


_SIMPLE = (
    (exceptions.NotAuthenticated, "auth.not_authenticated"),
    (exceptions.AuthenticationFailed, "auth.token_invalid"),
    (exceptions.PermissionDenied, "common.permission_denied"),
    (exceptions.NotFound, "common.not_found"),
    (exceptions.MethodNotAllowed, "common.method_not_allowed"),
    (exceptions.UnsupportedMediaType, "common.unsupported_media_type"),
    (exceptions.ParseError, "common.parse_error"),
    (exceptions.NotAcceptable, "common.not_acceptable"),
)


def exception_handler(exc, context):
    request = context.get("request")
    language = get_request_language(request)

    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()
    elif isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(as_serializer_error(exc))

    response = drf_exception_handler(exc, context)
    if response is None:
        if getattr(settings, "TESTING", False):
            return None
        logger.exception("Unhandled API error", exc_info=exc)
        response = Response(status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        code, message, fields = "common.server_error", t("common.server_error", language), None
    elif isinstance(exc, AppError):
        code, message = exc.key, exc.message(language)
        fields = {exc.field: [message]} if exc.field else None
    elif isinstance(exc, exceptions.ValidationError):
        data = response.data
        fields = data if isinstance(data, dict) else {"non_field_errors": data}
        code, message = "validation_error", _first_message(fields) or t("common.validation_error", language)
    elif isinstance(exc, exceptions.Throttled):
        wait = int(exc.wait or 1)
        code, message, fields = "common.rate_limited", t("common.rate_limited", language, seconds=wait), None
        response["Retry-After"] = str(wait)
    else:
        code, fields = "common.error", None
        for klass, key in _SIMPLE:
            if isinstance(exc, klass):
                code = key
                break
        message = t(code, language) if code != "common.error" else str(getattr(exc, "detail", exc))

    payload = {
        "error": {
            "code": code,
            "message": message,
            "fields": fields,
            "status": response.status_code,
            "request_id": getattr(request, "request_id", None)
            or getattr(getattr(request, "_request", None), "request_id", None),
        }
    }
    if isinstance(exc, AppError) and exc.extra:
        payload["error"].update(exc.extra)
    response.data = payload
    return response
