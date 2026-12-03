from __future__ import annotations


def client_ip(request) -> str | None:
    if request is None:
        return None
    meta = getattr(request, "META", {}) or {}
    forwarded = meta.get("HTTP_X_FORWARDED_FOR", "")
    candidate = forwarded.split(",")[0].strip() if forwarded else meta.get("REMOTE_ADDR", "")
    return candidate[:45] or None


def user_agent(request) -> str:
    if request is None:
        return ""
    return ((getattr(request, "META", {}) or {}).get("HTTP_USER_AGENT", "") or "")[:300]
