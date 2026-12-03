"""Delivery of BotDelus events to external systems."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from urllib.parse import quote

import httpx
from django.conf import settings
from django.core.cache import cache

SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets"
TOKEN_URL = "https://oauth2.googleapis.com/token"


class ConnectorError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.message = message[:400]
        self.status = status


def _http():
    from apps.ai.clients import get_http_client

    return get_http_client()


def _ok(response: httpx.Response) -> int:
    if response.status_code >= 400:
        raise ConnectorError(f"HTTP {response.status_code}: {response.text[:200]}", response.status_code)
    return response.status_code


def flatten(event: str, payload: dict) -> dict:
    """Common fields every connector understands."""
    contact = payload.get("contact") or {}
    lead = payload.get("lead") or {}
    order = payload.get("order") or {}
    data = lead.get("data") or {}
    return {
        "event": event,
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "bot": (payload.get("bot") or {}).get("name", ""),
        "title": lead.get("title") or order.get("title") or contact.get("name", ""),
        "name": str(data.get("name") or contact.get("name") or ""),
        "phone": str(data.get("phone") or contact.get("phone") or ""),
        "email": str(data.get("email") or contact.get("email") or ""),
        "channel": contact.get("channel", ""),
        "amount": order.get("amount", ""),
        "currency": order.get("currency", ""),
        "data": {**data, **({"order": order} if order else {})},
    }


# --------------------------------------------------------------------------- webhook
def send_webhook(integration, event: str, payload: dict) -> int:
    from apps.common.net import safe_request

    secrets = integration.get_secrets()
    body = json.dumps({"event": event, "data": payload}, ensure_ascii=False, default=str).encode("utf-8")
    signature = hmac.new((secrets.get("signing_secret") or "").encode(), body, hashlib.sha256).hexdigest()
    headers = {"Content-Type": "application/json", "X-BotDelus-Event": event, "X-BotDelus-Signature": f"sha256={signature}"}
    response = safe_request("POST", integration.config.get("url", ""), headers=headers, content=body, timeout=15,
                            max_bytes=20_000)
    if response.status_code >= 400:
        raise ConnectorError(f"HTTP {response.status_code}", response.status_code)
    return response.status_code


# --------------------------------------------------------------------------- Bitrix24
def send_bitrix24(integration, event: str, payload: dict) -> int:
    base = (integration.get_secrets().get("webhook_url") or "").rstrip("/")
    if not base:
        raise ConnectorError("webhook_url is missing")
    item = flatten(event, payload)
    comments = "\n".join(f"{k}: {v}" for k, v in item["data"].items())
    fields = {"TITLE": f"{item['title'] or 'BotDelus'} ({item['bot']})", "NAME": item["name"],
              "SOURCE_ID": integration.config.get("source_id", "WEB"),
              "SOURCE_DESCRIPTION": f"BotDelus · {item['channel']}", "COMMENTS": comments}
    if item["phone"]:
        fields["PHONE"] = [{"VALUE": item["phone"], "VALUE_TYPE": "WORK"}]
    if item["email"]:
        fields["EMAIL"] = [{"VALUE": item["email"], "VALUE_TYPE": "WORK"}]
    if item["amount"]:
        fields["OPPORTUNITY"] = item["amount"]
        fields["CURRENCY_ID"] = item["currency"] if item["currency"] != "XTR" else "USD"
    if integration.config.get("assigned_by_id"):
        fields["ASSIGNED_BY_ID"] = integration.config["assigned_by_id"]
    response = _http().post(f"{base}/crm.lead.add.json", json={"fields": fields, "params": {"REGISTER_SONET_EVENT": "Y"}},
                            timeout=20)
    status = _ok(response)
    if isinstance(response.json(), dict) and response.json().get("error"):
        raise ConnectorError(str(response.json().get("error_description") or response.json()["error"]))
    return status


# --------------------------------------------------------------------------- amoCRM / Kommo
def send_amocrm(integration, event: str, payload: dict) -> int:
    token = integration.get_secrets().get("access_token", "")
    subdomain = integration.config.get("subdomain", "")
    domain = integration.config.get("domain", "amocrm.ru")
    if not token or not re.fullmatch(r"[a-z0-9-]{2,64}", subdomain or ""):
        raise ConnectorError("subdomain or access token is missing")
    base = f"https://{subdomain}.{domain}/api/v4"
    item = flatten(event, payload)
    custom = []
    if item["phone"]:
        custom.append({"field_code": "PHONE", "values": [{"value": item["phone"], "enum_code": "WORK"}]})
    if item["email"]:
        custom.append({"field_code": "EMAIL", "values": [{"value": item["email"], "enum_code": "WORK"}]})
    lead = {"name": f"{item['title'] or 'BotDelus'} ({item['bot']})",
            "_embedded": {"contacts": [{"first_name": item["name"] or "BotDelus", "custom_fields_values": custom}]}}
    if item["amount"] and item["currency"] != "XTR":
        try:
            lead["price"] = int(float(item["amount"]))
        except ValueError:
            pass
    if integration.config.get("pipeline_id"):
        lead["pipeline_id"] = int(integration.config["pipeline_id"])
    headers = {"Authorization": f"Bearer {token}"}
    response = _http().post(f"{base}/leads/complex", json=[lead], headers=headers, timeout=20)
    status = _ok(response)
    try:
        lead_id = response.json()[0]["id"]
    except (ValueError, KeyError, IndexError, TypeError):
        return status
    note = "\n".join(f"{k}: {v}" for k, v in item["data"].items()) or item["event"]
    _http().post(f"{base}/leads/notes", json=[{"entity_id": lead_id, "note_type": "common", "params": {"text": note}}],
                 headers=headers, timeout=20)
    return status


# --------------------------------------------------------------------------- Google Sheets
def google_access_token(integration) -> str:
    secrets = integration.get_secrets()
    key = f"gsheets:token:{integration.pk}"
    cached = cache.get(key)
    if cached:
        return cached
    if secrets.get("service_account"):
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account

        credentials = service_account.Credentials.from_service_account_info(secrets["service_account"],
                                                                            scopes=[SHEETS_SCOPE])
        credentials.refresh(Request())
        token = credentials.token
    elif secrets.get("refresh_token"):
        response = _http().post(TOKEN_URL, data={
            "client_id": settings.GOOGLE_CLIENT_ID, "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "refresh_token": secrets["refresh_token"], "grant_type": "refresh_token"}, timeout=20)
        _ok(response)
        token = response.json().get("access_token", "")
    else:
        raise ConnectorError("Google account is not connected")
    cache.set(key, token, 3000)
    return token


def sheet_row(integration, event: str, payload: dict) -> list:
    item = flatten(event, payload)
    columns = integration.config.get("columns") or []
    base = [item["date"], item["event"], item["bot"], item["channel"], item["title"], item["name"], item["phone"],
            item["email"], item["amount"], item["currency"]]
    if columns:
        return base[:8] + [str(item["data"].get(c, "")) for c in columns]
    return base + [json.dumps(item["data"], ensure_ascii=False, default=str)[:45000]]


def send_google_sheets(integration, event: str, payload: dict) -> int:
    spreadsheet = integration.config.get("spreadsheet_id", "")
    sheet = integration.config.get("sheet_name") or "Sheet1"
    if not spreadsheet:
        raise ConnectorError("spreadsheet_id is missing")
    token = google_access_token(integration)
    headers = {"Authorization": f"Bearer {token}"}
    rows = [sheet_row(integration, event, payload)]
    if not integration.config.get("header_written"):
        header = ["Date", "Event", "Bot", "Channel", "Title", "Name", "Phone", "E-mail"]
        header += (integration.config.get("columns") or ["Amount", "Currency", "Data"])
        rows.insert(0, header)
    url = (f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet}/values/{quote(sheet + '!A1')}:append"
           f"?valueInputOption=USER_ENTERED&insertDataOption=INSERT_ROWS")
    response = _http().post(url, json={"values": rows}, headers=headers, timeout=20)
    status = _ok(response)
    if not integration.config.get("header_written"):
        integration.config = {**integration.config, "header_written": True}
        type(integration).objects.filter(pk=integration.pk).update(config=integration.config)
    return status


SENDERS = {"webhook": send_webhook, "bitrix24": send_bitrix24, "amocrm": send_amocrm,
           "google_sheets": send_google_sheets}
