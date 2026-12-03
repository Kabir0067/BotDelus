"""SSRF-safe outbound HTTP helpers (knowledge URLs, HTTP-request blocks, custom AI endpoints)."""
from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

import httpx
from django.conf import settings

from .exceptions import AppError

BLOCKED_HOSTS = {"localhost", "localhost.localdomain", "metadata.google.internal", "metadata", "169.254.169.254"}


def _ip_is_private(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return True
    return any(
        (ip.is_private, ip.is_loopback, ip.is_link_local, ip.is_multicast, ip.is_reserved, ip.is_unspecified)
    )


def host_is_public(hostname: str) -> bool:
    host = (hostname or "").strip().lower().strip(".").strip("[]")
    if not host or host in BLOCKED_HOSTS or host.endswith((".local", ".internal", ".localhost")):
        return False
    try:
        ipaddress.ip_address(host)
        return not _ip_is_private(host)
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        return False
    return bool(infos) and all(not _ip_is_private(info[4][0]) for info in infos)


def validate_public_url(url: str, *, https_only: bool = False) -> str:
    url = (url or "").strip()
    parsed = urlparse(url)
    allowed = {"https"} if https_only else {"http", "https"}
    if parsed.scheme not in allowed or not parsed.hostname:
        raise AppError("common.invalid_url", field="url")
    if parsed.username or parsed.password:
        raise AppError("common.invalid_url", field="url")
    if not settings.ALLOW_PRIVATE_NETWORK_URLS and not host_is_public(parsed.hostname):
        raise AppError("common.private_url", field="url")
    return url


@dataclass
class SafeResponse:
    status_code: int
    headers: dict
    content: bytes
    url: str

    @property
    def text(self) -> str:
        charset = "utf-8"
        content_type = self.headers.get("content-type", "")
        if "charset=" in content_type:
            charset = content_type.split("charset=")[-1].split(";")[0].strip() or "utf-8"
        try:
            return self.content.decode(charset, errors="replace")
        except LookupError:
            return self.content.decode("utf-8", errors="replace")

    def json(self):
        import json

        return json.loads(self.text)


def safe_request(method: str, url: str, *, headers: dict | None = None, json_body=None, content=None,
                 timeout: float = 10.0, max_bytes: int = 2_000_000, max_redirects: int = 3) -> SafeResponse:
    """Perform an HTTP request, re-validating every redirect hop and capping the body size."""
    current = validate_public_url(url)
    request_headers = {"User-Agent": "BotDelus/1.0 (+https://botdelus.app)", **(headers or {})}
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        for _ in range(max_redirects + 1):
            with client.stream(method.upper(), current, headers=request_headers, json=json_body, content=content) as resp:
                if resp.is_redirect and resp.headers.get("location"):
                    current = validate_public_url(urljoin(current, resp.headers["location"]))
                    method, json_body, content = "GET", None, None
                    continue
                body = bytearray()
                for chunk in resp.iter_bytes():
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        break
                return SafeResponse(resp.status_code, {k.lower(): v for k, v in resp.headers.items()}, bytes(body[:max_bytes]), current)
    raise AppError("common.too_many_redirects")
