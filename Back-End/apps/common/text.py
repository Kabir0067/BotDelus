"""Text utilities: templating, Telegram-safe HTML, JSON extraction from LLM output."""
from __future__ import annotations

import html
import json
import re
from typing import Any

VARIABLE_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_.]*)\s*(?:\|\s*([^}]*?)\s*)?\}\}")
VARIABLE_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$")
THINK_RE = re.compile(r"<(think|thinking|reasoning)>.*?</\1>", re.S | re.I)


def lookup(variables: dict, path: str) -> Any:
    value: Any = variables
    for part in path.split("."):
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return None
    return value


def render_template(text: str, variables: dict) -> str:
    """Replace `{{name}}` / `{{name|fallback}}` placeholders."""
    if not text or "{{" not in text:
        return text or ""

    def repl(match):
        value = lookup(variables, match.group(1))
        if value is None or value == "":
            return match.group(2) or ""
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)[:1000]
        return str(value)

    return VARIABLE_RE.sub(repl, text)


def truncate(text: str, limit: int, suffix: str = "…") -> str:
    text = text or ""
    return text if len(text) <= limit else text[: max(0, limit - len(suffix))].rstrip() + suffix


def strip_reasoning(text: str) -> str:
    """Remove <think>…</think> blocks some reasoning models emit."""
    if not text:
        return ""
    text = THINK_RE.sub("", text)
    if "</think>" in text.lower():
        text = re.split(r"</think>", text, flags=re.I)[-1]
    return text.strip()


def markdown_to_telegram_html(text: str) -> str:
    """Convert the small Markdown subset LLMs produce to Telegram-safe HTML."""
    if not text:
        return ""
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"```(?:\w+)?\n?(.*?)```", lambda m: f"<pre>{m.group(1).strip()}</pre>", escaped, flags=re.S)
    escaped = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped, flags=re.S)
    escaped = re.sub(r"__(.+?)__", r"<b>\1</b>", escaped, flags=re.S)
    escaped = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)\*(?!\w)", r"<i>\1</i>", escaped)
    escaped = re.sub(r"^#{1,6}\s*(.+)$", r"<b>\1</b>", escaped, flags=re.M)
    escaped = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', escaped)
    escaped = re.sub(r"^\s*[-*]\s+", "• ", escaped, flags=re.M)
    return escaped


def extract_json(text: str) -> Any:
    """Best-effort JSON extraction from model output (fences, prose, trailing commas)."""
    if not text:
        raise ValueError("empty output")
    cleaned = strip_reasoning(text).strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.S | re.I)
    if fence:
        cleaned = fence.group(1).strip()
    for candidate in (cleaned, _outermost(cleaned)):
        if not candidate:
            continue
        for variant in (candidate, re.sub(r",\s*([}\]])", r"\1", candidate)):
            try:
                return json.loads(variant)
            except (json.JSONDecodeError, TypeError):
                continue
    raise ValueError("no valid JSON found in model output")


def _outermost(text: str) -> str:
    starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not starts:
        return ""
    start = min(starts)
    closer = "}" if text[start] == "{" else "]"
    end = text.rfind(closer)
    return text[start : end + 1] if end > start else ""
