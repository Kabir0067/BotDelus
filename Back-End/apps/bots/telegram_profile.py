"""Telegram bot profile: the command menu (the "/" button), description and short description."""
from __future__ import annotations

import re

from apps.common.exceptions import AppError
from apps.common.i18n import L, localized

from .telegram import TelegramClient, TelegramError

COMMAND_RE = re.compile(r"^[a-z0-9_]{1,32}$")
MAX_COMMANDS = 50


def suggested_commands(bot) -> list[dict]:
    """/start, /menu and every `command` block of the scenario."""
    from apps.flows.services import get_flow

    lang = bot.resolved_language()
    commands = [{"command": "start", "description": localized(L("Start", "Начать", "Оғоз"), lang)},
                {"command": "menu", "description": localized(L("Main menu", "Главное меню", "Менюи асосӣ"), lang)}]
    seen = {"start", "menu"}
    for node in get_flow(bot).graph.get("nodes", []):
        if (node.get("data") or {}).get("nodeType") != "command":
            continue
        name = str(node["data"].get("command") or "").strip().lstrip("/").lower()
        if COMMAND_RE.match(name) and name not in seen:
            seen.add(name)
            commands.append({"command": name, "description": localized(L(f"/{name}", f"/{name}"), lang)})
    return commands


def normalize_commands(items) -> list[dict]:
    clean, seen = [], set()
    for item in items or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("command") or "").strip().lstrip("/").lower()
        description = str(item.get("description") or "").strip()[:256]
        if not name:
            continue
        if not COMMAND_RE.match(name):
            raise AppError("telegram.command_invalid", field="commands", command=name)
        if not description:
            raise AppError("telegram.command_description", field="commands", command=name)
        if name not in seen:
            seen.add(name)
            clean.append({"command": name, "description": description})
    return clean[:MAX_COMMANDS]


def sync(bot) -> tuple[bool, str]:
    """Push the profile to Telegram. Never raises: returns (ok, error)."""
    if not bot.telegram_connected:
        return False, "not_connected"
    client = TelegramClient(bot.get_telegram_token())
    try:
        client.call("setMyCommands", {"commands": bot.telegram_commands or suggested_commands(bot)})
        client.call("setMyDescription", {"description": bot.telegram_description or ""})
        client.call("setMyShortDescription", {"short_description": bot.telegram_short_description or ""})
    except TelegramError as exc:
        return False, exc.description[:300]
    return True, ""
