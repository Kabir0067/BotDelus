"""Graph validation with bilingual, node-level error messages for the builder UI."""
from __future__ import annotations

import re
from collections import Counter, deque

from apps.common.messages import t
from apps.common.text import VARIABLE_NAME_RE, VARIABLE_RE

from .graph import DEFAULT_HANDLES, button_id, find_start, node_data, node_type
from .nodes import BUILTIN_VARIABLES, CONDITION_OPERATORS, CURRENCIES, HTTP_METHODS, INPUT_TYPES, NODE_TYPES

MAX_NODES = 300
MAX_EDGES = 1000
MAX_TEXT = 4096
MAX_BUTTONS = 12
MAX_BUTTON_LABEL = 64
COMMAND_RE = re.compile(r"^/[a-zA-Z0-9_]{1,32}$")
URL_RE = re.compile(r"^(https?://|\{\{)", re.I)


class _Collector:
    def __init__(self, language: str):
        self.language = language
        self.errors: list[dict] = []
        self.warnings: list[dict] = []

    def add(self, level: str, code: str, node_id: str | None = None, field: str | None = None, **params):
        item = {"code": code, "message": t(f"flow.{code}", self.language, **params), "node_id": node_id,
                "field": field}
        (self.errors if level == "error" else self.warnings).append(item)


def _texts(data: dict) -> list[str]:
    out = []
    for key in ("text", "prompt", "intro_text", "instructions", "value", "url", "image_url", "file_url"):
        value = data.get(key)
        if isinstance(value, str):
            out.append(value)
    for button in data.get("buttons") or []:
        if isinstance(button, dict):
            out.append(str(button.get("label") or ""))
    return out


def _check_node(c: _Collector, node: dict, kind: str, data: dict, defined: set[str]):
    nid = str(node.get("id"))
    for key in ("text", "prompt", "intro_text", "instructions"):
        if isinstance(data.get(key), str) and len(data[key]) > MAX_TEXT:
            c.add("error", "text_too_long", nid, key, limit=MAX_TEXT)

    def need_variable(key: str, required: bool = True):
        value = str(data.get(key) or "").strip()
        if not value:
            if required:
                c.add("error", "variable_required", nid, key)
            return
        if not VARIABLE_NAME_RE.match(value):
            c.add("error", "variable_invalid", nid, key, name=value)
        else:
            defined.add(value)

    if kind == "command":
        if not COMMAND_RE.match(str(data.get("command") or "")):
            c.add("error", "command_invalid", nid, "command")
    elif kind == "message":
        if not any(str(data.get(k) or "").strip() for k in ("text", "image_url", "file_url")):
            c.add("error", "message_empty", nid, "text")
        for button in data.get("link_buttons") or []:
            if not isinstance(button, dict) or not button.get("label") or not URL_RE.match(str(button.get("url") or "")):
                c.add("error", "link_button_invalid", nid, "link_buttons")
                break
    elif kind == "buttons":
        if not str(data.get("text") or "").strip():
            c.add("error", "text_required", nid, "text")
        if (data.get("keyboard") or "inline") not in ("inline", "reply"):
            c.add("error", "keyboard_invalid", nid, "keyboard")
        buttons = data.get("buttons") or []
        if not isinstance(buttons, list) or not buttons:
            c.add("error", "buttons_required", nid, "buttons")
        elif len(buttons) > MAX_BUTTONS:
            c.add("error", "too_many_buttons", nid, "buttons", limit=MAX_BUTTONS)
        else:
            ids = [button_id(b, i) for i, b in enumerate(buttons) if isinstance(b, dict)]
            if len(ids) != len(set(ids)):
                c.add("error", "duplicate_button_ids", nid, "buttons")
            for b in buttons:
                label = str((b or {}).get("label") or "").strip() if isinstance(b, dict) else ""
                if not label or len(label) > MAX_BUTTON_LABEL:
                    c.add("error", "button_label_invalid", nid, "buttons", limit=MAX_BUTTON_LABEL)
                    break
    elif kind == "question":
        if not str(data.get("text") or "").strip():
            c.add("error", "text_required", nid, "text")
        need_variable("variable")
        input_type = data.get("input_type") or "text"
        if input_type not in INPUT_TYPES:
            c.add("error", "input_type_invalid", nid, "input_type")
        if input_type == "choice" and not [x for x in data.get("choices") or [] if str(x).strip()]:
            c.add("error", "choices_required", nid, "choices")
    elif kind == "condition":
        need_variable("variable")
        defined.discard(str(data.get("variable") or ""))
        if (data.get("operator") or "equals") not in CONDITION_OPERATORS:
            c.add("error", "operator_invalid", nid, "operator")
        if data.get("operator") == "regex":
            try:
                re.compile(str(data.get("value") or ""))
            except re.error:
                c.add("error", "regex_invalid", nid, "value")
    elif kind == "set_variable":
        need_variable("variable")
    elif kind == "ai_reply":
        if not str(data.get("prompt") or "").strip():
            c.add("error", "prompt_required", nid, "prompt")
        need_variable("save_to", required=False)
    elif kind == "http_request":
        if not URL_RE.match(str(data.get("url") or "")):
            c.add("error", "url_invalid", nid, "url")
        if (data.get("method") or "GET").upper() not in HTTP_METHODS:
            c.add("error", "method_invalid", nid, "method")
        need_variable("save_to", required=False)
    elif kind == "lead":
        for name in data.get("fields") or []:
            if not VARIABLE_NAME_RE.match(str(name)):
                c.add("error", "variable_invalid", nid, "fields", name=name)
                break
    elif kind == "payment":
        if not str(data.get("title") or "").strip():
            c.add("error", "text_required", nid, "title")
        currency = str(data.get("currency") or "XTR").upper()
        if currency not in CURRENCIES:
            c.add("error", "currency_invalid", nid, "currency")
        amount = str(data.get("amount") or "").strip()
        if "{{" not in amount:
            try:
                value = float(amount.replace(",", "."))
            except ValueError:
                value = 0
            if value <= 0 or (currency == "XTR" and not value.is_integer()):
                c.add("error", "amount_invalid", nid, "amount")
        link = str(data.get("payment_link") or "")
        if link and not URL_RE.match(link):
            c.add("error", "url_invalid", nid, "payment_link")
    elif kind == "tag":
        if not [x for x in data.get("tags") or [] if str(x).strip()]:
            c.add("error", "tags_required", nid, "tags")
    elif kind == "sequence":
        if not str(data.get("sequence_id") or "").strip():
            c.add("error", "sequence_required", nid, "sequence_id")
    elif kind == "delay":
        try:
            seconds = int(data.get("seconds") or 0)
        except (TypeError, ValueError):
            seconds = 0
        if not 1 <= seconds <= 86400:
            c.add("error", "delay_invalid", nid, "seconds")


def _valid_handles(kind: str, data: dict) -> set | None:
    if kind == "buttons":
        return {button_id(b, i) for i, b in enumerate(data.get("buttons") or []) if isinstance(b, dict)}
    outputs = NODE_TYPES.get(kind, {}).get("outputs")
    if outputs == ["default"]:
        return None
    return set(outputs or [])


def validate_graph(graph, language: str = "en") -> dict:
    c = _Collector(language)
    if not isinstance(graph, dict) or not isinstance(graph.get("nodes"), list) or not isinstance(graph.get("edges", []), list):
        c.add("error", "invalid_structure")
        return {"valid": False, "errors": c.errors, "warnings": c.warnings, "stats": {}}
    nodes, edges = graph["nodes"], graph.get("edges") or []
    if len(nodes) > MAX_NODES:
        c.add("error", "too_many_nodes", limit=MAX_NODES)
    if len(edges) > MAX_EDGES:
        c.add("error", "too_many_edges", limit=MAX_EDGES)

    index: dict[str, dict] = {}
    defined: set[str] = set(BUILTIN_VARIABLES)
    used: set[str] = set()
    types = Counter()
    for node in nodes:
        if not isinstance(node, dict) or not node.get("id"):
            c.add("error", "node_without_id")
            continue
        nid = str(node["id"])
        if nid in index:
            c.add("error", "duplicate_node_id", nid)
            continue
        kind = node_type(node)
        if kind not in NODE_TYPES:
            c.add("error", "unknown_node_type", nid, type=kind or "?")
            continue
        index[nid] = node
        types[kind] += 1
        data = node_data(node)
        _check_node(c, node, kind, data, defined)
        for text in _texts(data):
            used.update(m.group(1).split(".")[0] for m in VARIABLE_RE.finditer(text))

    if types["start"] == 0:
        c.add("error", "no_start")
    elif types["start"] > 1:
        c.add("error", "multiple_starts")

    adjacency: dict[str, list[str]] = {nid: [] for nid in index}
    used_handles: dict[str, set] = {nid: set() for nid in index}
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        source, target = str(edge.get("source") or ""), str(edge.get("target") or "")
        if source not in index or target not in index:
            c.add("error", "edge_unknown_node", source or None)
            continue
        kind = node_type(index[source])
        handle = edge.get("sourceHandle")
        allowed = _valid_handles(kind, node_data(index[source]))
        if allowed is not None and not allowed:
            c.add("warning", "edge_from_terminal", source)
            continue
        if allowed is not None and handle not in allowed and not (kind == "ai_chat" and handle in DEFAULT_HANDLES):
            c.add("error", "invalid_handle", source, handle=handle or "default")
            continue
        adjacency[source].append(target)
        used_handles[source].add(handle if handle not in DEFAULT_HANDLES else "default")

    start = find_start(graph)
    if start is not None and str(start.get("id")) in index:
        start_id = str(start["id"])
        if not adjacency.get(start_id):
            c.add("error", "start_not_connected", start_id)
        roots = [start_id] + [nid for nid, n in index.items() if node_type(n) == "command"]
        seen, queue = set(roots), deque(roots)
        while queue:
            for nxt in adjacency.get(queue.popleft(), []):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        for nid in index:
            if nid not in seen:
                c.add("warning", "unreachable", nid)

    for nid, node in index.items():
        kind = node_type(node)
        data = node_data(node)
        if kind == "buttons":
            missing = _valid_handles(kind, data) - used_handles[nid]
            if missing:
                c.add("warning", "button_not_connected", nid, count=len(missing))
        elif kind == "condition" and used_handles[nid] != {"true", "false"}:
            c.add("warning", "condition_branch_missing", nid)
        elif kind == "command" and not adjacency.get(nid):
            c.add("warning", "command_not_connected", nid)

    unknown = sorted(v for v in used - defined if v)
    if unknown:
        c.add("warning", "unknown_variables", None, names=", ".join(unknown[:10]))

    return {
        "valid": not c.errors,
        "errors": c.errors,
        "warnings": c.warnings,
        "stats": {
            "nodes": sum(types.values()),
            "edges": len(edges),
            "by_type": dict(types),
            "uses_ai": bool(types["ai_reply"] or types["ai_chat"]),
            "variables": sorted(defined - set(BUILTIN_VARIABLES)),
        },
    }
