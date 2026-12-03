"""Meta Graph API client: WhatsApp Cloud API + Instagram Messaging (send, verify, parse webhooks)."""
from __future__ import annotations

import hashlib
import hmac
import logging
import re

import httpx
from django.conf import settings

logger = logging.getLogger("botdelus.channels")


class MetaError(Exception):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.message = message[:300]
        self.status = status


def _http():
    from apps.ai.clients import get_http_client  # shared, pooled and mockable outbound client

    return get_http_client()


def _check(response: httpx.Response) -> dict:
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.status_code >= 400 or (isinstance(data, dict) and data.get("error")):
        error = (data.get("error") or {}) if isinstance(data, dict) else {}
        raise MetaError(error.get("message") or f"HTTP {response.status_code}", response.status_code)
    return data


def graph_url(kind: str, path: str) -> str:
    base = settings.INSTAGRAM_GRAPH_URL if kind == "instagram" else settings.META_GRAPH_URL
    return f"{base}/{settings.META_GRAPH_VERSION}/{path.lstrip('/')}"


def request(kind: str, method: str, path: str, token: str, **kwargs) -> dict:
    try:
        response = _http().request(method, graph_url(kind, path), headers={"Authorization": f"Bearer {token}"},
                                   timeout=30, **kwargs)
    except httpx.HTTPError as exc:
        raise MetaError(f"Network error: {exc}") from exc
    return _check(response)


def verify_signature(app_secret: str, body: bytes, header: str) -> bool:
    if not app_secret:
        return False
    expected = "sha256=" + hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header or "")


def account_info(kind: str, external_id: str, token: str) -> dict:
    if kind == "whatsapp":
        data = request(kind, "GET", f"{external_id}?fields=display_phone_number,verified_name", token)
        return {"display_name": data.get("verified_name") or data.get("display_phone_number") or external_id,
                "phone": data.get("display_phone_number", "")}
    data = request(kind, "GET", "me?fields=user_id,username,name", token)
    return {"display_name": data.get("username") or data.get("name") or external_id,
            "account_id": str(data.get("user_id") or data.get("id") or external_id)}


# --------------------------------------------------------------------------- formatting
def whatsapp_text(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"*\1*", text or "", flags=re.S)
    return re.sub(r"^#{1,6}\s*(.+)$", r"*\1*", text, flags=re.M)


def plain_text(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text or "", flags=re.S)
    return re.sub(r"^#{1,6}\s*", "", text, flags=re.M)


def with_links(text: str, links: list[dict]) -> str:
    lines = [text] if text else []
    lines += [f"🔗 {link['label']}: {link['url']}" for link in links if link.get("url")]
    return "\n".join(lines)


def whatsapp_messages(out, menu_label: str = "Menu") -> list[dict]:
    """Engine Outgoing → list of WhatsApp Cloud API message payloads (without `to`)."""
    text = whatsapp_text(with_links(out.text, out.links))
    payloads = []
    if out.image_url:
        payloads.append({"type": "image", "image": {"link": out.image_url, "caption": text[:1024]}})
        text = "" if len(text) <= 1024 else text
    elif out.file_url:
        payloads.append({"type": "document", "document": {"link": out.file_url}})
    buttons = out.buttons
    if buttons and len(buttons) <= 3 and all(len(b["label"]) <= 20 for b in buttons):
        payloads.append({"type": "interactive", "interactive": {
            "type": "button", "body": {"text": (text or "👇")[:1024]},
            "action": {"buttons": [{"type": "reply", "reply": {"id": b["token"], "title": b["label"][:20]}}
                                   for b in buttons]}}})
    elif buttons and len(buttons) <= 10:
        payloads.append({"type": "interactive", "interactive": {
            "type": "list", "body": {"text": (text or "👇")[:1024]},
            "action": {"button": menu_label[:20], "sections": [{"title": menu_label[:24], "rows": [
                {"id": b["token"], "title": b["label"][:24]} for b in buttons]}]}}})
    elif buttons:
        numbered = "\n".join(f"{i}. {b['label']}" for i, b in enumerate(buttons, 1))
        payloads.append({"type": "text", "text": {"body": f"{text}\n\n{numbered}"[:4096]}})
    elif text:
        payloads.append({"type": "text", "text": {"body": text[:4096], "preview_url": True}})
    return payloads


def instagram_messages(out) -> list[dict]:
    text = plain_text(with_links(out.text, out.links))
    payloads = []
    if out.image_url:
        payloads.append({"attachment": {"type": "image", "payload": {"url": out.image_url}}})
    if out.buttons and len(out.buttons) <= 13:
        payloads.append({"text": (text or "👇")[:1000], "quick_replies": [
            {"content_type": "text", "title": b["label"][:20], "payload": b["token"]} for b in out.buttons]})
    elif out.buttons:
        numbered = "\n".join(f"{i}. {b['label']}" for i, b in enumerate(out.buttons, 1))
        payloads.append({"text": f"{text}\n\n{numbered}"[:1000]})
    elif text:
        for start in range(0, len(text), 1000):
            payloads.append({"text": text[start:start + 1000]})
    return payloads


def send(connection, recipient: str, out, menu_label: str = "Menu"):
    token = connection.get_access_token()
    if connection.kind == "whatsapp":
        for payload in whatsapp_messages(out, menu_label):
            request("whatsapp", "POST", f"{connection.external_id}/messages", token,
                    json={"messaging_product": "whatsapp", "recipient_type": "individual", "to": recipient, **payload})
    else:
        for message in instagram_messages(out):
            request("instagram", "POST", "me/messages", token,
                    json={"recipient": {"id": recipient}, "message": message})


# --------------------------------------------------------------------------- webhook parsing
def parse_whatsapp(payload: dict) -> list[dict]:
    """→ [{"id", "from", "name", "text", "button", "attachment"}]"""
    events = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            names = {c.get("wa_id"): (c.get("profile") or {}).get("name", "") for c in value.get("contacts") or []}
            for msg in value.get("messages") or []:
                kind = msg.get("type")
                event = {"id": msg.get("id", ""), "from": msg.get("from", ""), "name": names.get(msg.get("from"), ""),
                         "text": "", "button": "", "attachment": None}
                if kind == "text":
                    event["text"] = (msg.get("text") or {}).get("body", "")
                elif kind == "interactive":
                    reply = (msg.get("interactive") or {})
                    picked = reply.get("button_reply") or reply.get("list_reply") or {}
                    event["button"], event["text"] = picked.get("id", ""), picked.get("title", "")
                elif kind == "button":
                    event["text"] = (msg.get("button") or {}).get("text", "")
                elif kind in ("image", "document", "audio", "video", "sticker", "voice"):
                    media = msg.get(kind) or {}
                    event["attachment"] = {"type": {"image": "photo", "audio": "voice"}.get(kind, kind),
                                           "external_id": media.get("id", ""), "file_name": media.get("filename", ""),
                                           "mime_type": media.get("mime_type", "")}
                    event["text"] = media.get("caption", "")
                elif kind == "location":
                    loc = msg.get("location") or {}
                    event["attachment"] = {"type": "location", "latitude": loc.get("latitude"),
                                           "longitude": loc.get("longitude")}
                elif kind == "contacts":
                    phones = ((msg.get("contacts") or [{}])[0].get("phones") or [{}])
                    event["attachment"] = {"type": "contact", "phone_number": phones[0].get("phone", "")}
                events.append(event)
    return events


def parse_instagram(payload: dict) -> list[dict]:
    events = []
    for entry in payload.get("entry") or []:
        for item in entry.get("messaging") or []:
            message = item.get("message") or {}
            if message.get("is_echo"):
                continue
            event = {"id": message.get("mid") or (item.get("postback") or {}).get("mid", ""),
                     "from": str((item.get("sender") or {}).get("id", "")), "name": "", "text": message.get("text", ""),
                     "button": (message.get("quick_reply") or {}).get("payload", ""), "attachment": None}
            if item.get("postback"):
                event["button"] = item["postback"].get("payload", "")
                event["text"] = item["postback"].get("title", "")
            for attachment in message.get("attachments") or []:
                kind = attachment.get("type")
                event["attachment"] = {"type": {"image": "photo", "audio": "voice", "file": "document"}.get(kind, kind),
                                       "external_id": (attachment.get("payload") or {}).get("url", "")}
                break
            if event["from"]:
                events.append(event)
    return events
