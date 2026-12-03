"""Channel-agnostic flow engine: executes a published (or draft) graph for one conversation."""
from __future__ import annotations

import hashlib
import logging
import re
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.utils import timezone

from apps.common.messages import t
from apps.common.text import lookup, render_template, truncate
from apps.flows.graph import button_id, find_start, index_nodes, next_node_id, node_data, node_type

logger = logging.getLogger("botdelus.runtime")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$")
FAQ_DIRECT_THRESHOLD = 0.72
PERSISTENT_FIELDS = {"phone": "phone", "email": "email"}
MEDIA_INPUTS = {
    "photo": {"photo"},
    "file": {"document", "photo", "video", "audio"},
    "voice": {"voice", "audio"},
    "location": {"location"},
    "media": {"photo", "document", "video", "audio", "voice", "sticker"},
}
ZERO_DECIMAL_CURRENCIES = {"XTR", "JPY", "KRW", "VND", "CLP", "ISK", "UGX", "XAF", "XOF"}
CANCEL_WORDS = {"/cancel", "cancel", "отмена", "отменить", "stop", "стоп"}


def button_token(node_id: str, bid: str) -> str:
    return "b:" + hashlib.sha1(f"{node_id}|{bid}".encode()).hexdigest()[:20]


@dataclass
class Incoming:
    kind: str = "text"  # start | text | button | command | media | payment
    text: str = ""
    button: str = ""
    attachment: dict | None = None  # {"id", "type", "file_name", "transcript", "latitude", "longitude", "phone_number"}
    payment: dict | None = None  # {"order_id": ...}


@dataclass
class Outgoing:
    text: str = ""
    buttons: list = field(default_factory=list)  # [{"id", "label", "token"}]
    links: list = field(default_factory=list)  # [{"label", "url"}]
    image_url: str = ""
    file_url: str = ""
    node_id: str = ""
    ai: bool = False
    keyboard: str = "inline"  # inline | reply
    columns: int = 1
    request: str = ""  # contact | location (Telegram "share" buttons)
    remove_keyboard: bool = False
    invoice: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def minor_units(amount: Decimal, currency: str) -> int:
    return int((amount if currency in ZERO_DECIMAL_CURRENCIES else amount * 100).to_integral_value())


def _norm_choice(text: str) -> str:
    text = (text or "").lower().replace("ё", "е")
    text = re.sub(r"[‐-―−-]", "-", text)  # all kinds of dashes → "-"
    text = re.sub(r"[^\w\s$€£₽%+.,-]", " ", text)  # drop emoji and decoration
    return re.sub(r"\s+", " ", text).strip()


def match_choice(value: str, options: list[str]) -> tuple[bool, str]:
    """Accept what people actually type: any case, other dashes, no emoji, the option number or a unique part."""
    for option in options:
        if option.strip().lower() == value.lower():
            return True, option
    if value.isdigit() and 1 <= int(value) <= len(options) and not any(_norm_choice(o) == value for o in options):
        return True, options[int(value) - 1]
    wanted = _norm_choice(value)
    normalized = [_norm_choice(o) for o in options]
    for option, norm in zip(options, normalized):
        if norm and norm == wanted:
            return True, option
    if len(wanted) >= 3:
        partial = [o for o, n in zip(options, normalized) if n and (n.startswith(wanted) or wanted in n)]
        if len(partial) == 1:
            return True, partial[0]
        inside = [o for o, n in zip(options, normalized) if len(n) >= 3 and re.search(rf"(^|\W){re.escape(n)}(\W|$)", wanted)]
        if len(inside) == 1:
            return True, inside[0]
    return False, ""


def validate_input(input_type: str, value: str, choices: list) -> tuple[bool, str]:
    value = (value or "").strip()
    if not value:
        return False, ""
    if input_type == "number":
        try:
            number = float(value.replace(",", ".").replace(" ", ""))
        except ValueError:
            return False, ""
        return True, str(int(number)) if number.is_integer() else str(number)
    if input_type == "email":
        return (True, value.lower()) if EMAIL_RE.match(value) else (False, "")
    if input_type == "phone":
        digits = re.sub(r"\D", "", value)
        if not 7 <= len(digits) <= 15:
            return False, ""
        return True, ("+" + digits) if value.lstrip().startswith("+") or len(digits) > 10 else digits
    if input_type == "choice":
        return match_choice(value, [str(c) for c in choices or []])
    return True, truncate(value, 2000)


def evaluate(operator: str, left, right: str) -> bool:
    left_str = "" if left is None else str(left)
    right_str = "" if right is None else str(right)
    if operator == "is_set":
        return left_str.strip() != ""
    if operator == "is_empty":
        return left_str.strip() == ""
    if operator in {"gt", "gte", "lt", "lte"}:
        try:
            a, b = float(left_str.replace(",", ".")), float(right_str.replace(",", "."))
        except ValueError:
            return False
        return {"gt": a > b, "gte": a >= b, "lt": a < b, "lte": a <= b}[operator]
    a, b = left_str.strip().lower(), right_str.strip().lower()
    if operator == "equals":
        return a == b
    if operator == "not_equals":
        return a != b
    if operator == "contains":
        return b in a
    if operator == "not_contains":
        return b not in a
    if operator == "starts_with":
        return a.startswith(b)
    if operator == "has_tag":
        return b in [str(x).lower() for x in (left or [])] if isinstance(left, list) else False
    if operator == "regex":
        try:
            return re.search(right_str, left_str, re.I) is not None
        except re.error:
            return False
    return False


class FlowEngine:
    MAX_STEPS = 60

    def __init__(self, *, bot, graph: dict, conversation, contact, channel: str, language: str,
                 history: Callable[[], list[dict]] | None = None, test: bool = False, user=None):
        self.bot = bot
        self.graph = graph or {}
        self.nodes = index_nodes(self.graph)
        self.conversation = conversation
        self.contact = contact
        self.channel = channel
        self.language = language
        self.history = history or (lambda: [])
        self.test = test
        self.user = user
        state = conversation.state or {}
        self.vars: dict = dict(state.get("vars") or {})
        self.started = bool(state.get("started"))
        self.out: list[Outgoing] = []
        self.trace: list[dict] = []
        self.events = {"ai": 0, "leads": 0, "handoffs": 0, "unanswered": 0, "payments": 0}
        self.waiting_node: str | None = conversation.current_node_id if conversation.waiting else None
        self.finished = False
        self.delayed = False
        self.handoff = False

    # ------------------------------------------------------------------ helpers
    def context(self) -> dict:
        now = timezone.localtime()
        contact = self.contact
        base = {
            "first_name": contact.first_name or "", "last_name": contact.last_name or "",
            "full_name": f"{contact.first_name} {contact.last_name}".strip(), "username": contact.username or "",
            "user_id": contact.external_id, "language": self.language, "channel": self.channel,
            "bot_name": self.bot.name, "today": now.strftime("%d.%m.%Y"), "now": now.strftime("%H:%M"),
            "phone": contact.phone, "email": contact.email, "tags": list(contact.tags or []),
        }
        return {**base, **(contact.variables or {}), **self.vars}

    def render(self, text) -> str:
        return render_template(str(text or ""), self.context())

    def say(self, text: str = "", **kwargs):
        if text or kwargs.get("image_url") or kwargs.get("file_url") or kwargs.get("invoice"):
            self.out.append(Outgoing(text=text, **kwargs))

    def note(self, node_id: str, kind: str, info: str = ""):
        self.trace.append({"node_id": node_id, "type": kind, "info": info[:300]})

    def set_wait(self, node_id: str):
        self.waiting_node = node_id

    def buttons_for(self, node_id: str, data: dict) -> list[dict]:
        out = []
        for index, button in enumerate(data.get("buttons") or []):
            if isinstance(button, dict):
                bid = button_id(button, index)
                out.append({"id": bid, "label": self.render(button.get("label") or bid),
                            "token": button_token(node_id, bid)})
        return out

    def ai(self, text: str, *, instructions: str = "", use_knowledge=None) -> str:
        from .ai_bridge import generate_reply

        self.events["ai"] += 1
        result = generate_reply(self.bot, text, language=self.language, history=self.history(),
                                instructions=instructions, use_knowledge=use_knowledge, user=self.user)
        return result.text

    def remember(self, name: str, value):
        self.vars[name] = value
        self.vars["last_input"] = value if isinstance(value, str) else str(value.get("file_name") or value.get("type"))

    def finalize(self) -> list[Outgoing]:
        """Hide Telegram reply keyboards once they are no longer needed."""
        reply_keyboard_shown = bool(self.vars.get("_rk"))
        for out in self.out:
            if out.keyboard == "reply" or out.request:
                reply_keyboard_shown = True
            elif reply_keyboard_shown and not out.buttons and not out.invoice:
                out.remove_keyboard = True
                reply_keyboard_shown = False
        self.vars["_rk"] = reply_keyboard_shown
        return self.out

    # ------------------------------------------------------------------ entry point
    def handle(self, incoming: Incoming) -> list[Outgoing]:
        self._handle(incoming)
        return self.finalize()

    def _handle(self, incoming: Incoming):
        if incoming.kind == "payment":
            self.on_payment_success(incoming)
            return
        text = (incoming.text or "").strip()
        low = text.lower().split("@")[0] if text.startswith("/") else text.lower()
        if incoming.kind == "start" or low in ("/start", "/restart"):
            self.restart()
            return
        if text.startswith("/"):
            command = self.find_command(low.split()[0])
            if command:
                self.reset()
                self.note(command, "command")
                self.run_from(next_node_id(self.graph, command))
                return
            if low == "/menu" and "menu" in self.nodes and not (
                self.waiting_node and node_type(self.nodes.get(self.waiting_node, {})) == "ai_chat"
            ):
                self.reset()
                self.run_from("menu")
                return
        node = self.nodes.get(self.waiting_node or "")
        if node is not None:
            handler = getattr(self, f"on_{node_type(node)}", None)
            if handler is not None:
                handler(node, incoming)
                return
        if not self.started:
            self.restart()
            return
        self.fallback(incoming)

    def find_command(self, command: str) -> str | None:
        for nid, node in self.nodes.items():
            if node_type(node) == "command" and str(node_data(node).get("command", "")).lower() == command:
                return nid
        return None

    def reset(self):
        keep = {k: v for k, v in self.vars.items() if k == "_rk"}
        self.vars = {**{k: v for k, v in self.vars.items() if not k.startswith("_")}, **keep}
        self.waiting_node = None
        self.started = True

    def restart(self):
        self.reset()
        self.vars = {k: v for k, v in self.vars.items() if k == "_rk"}
        start = find_start(self.graph)
        if start is None:
            self.say(t("runtime.no_flow", self.language))
            self.finished = True
            return
        self.note(str(start["id"]), "start")
        self.run_from(next_node_id(self.graph, str(start["id"])))

    # ------------------------------------------------------------------ waiting handlers
    def resolve_button(self, node_id: str, data: dict, incoming: Incoming) -> dict | None:
        buttons = self.buttons_for(node_id, data)
        if incoming.button:
            for button in buttons:
                if incoming.button in (button["id"], button["token"]):
                    return button
        text = (incoming.text or "").strip().lower()
        if text:
            for button in buttons:
                if button["label"].strip().lower() == text:
                    return button
            if text.isdigit() and 1 <= int(text) <= len(buttons):
                return buttons[int(text) - 1]
        return None

    def resolve_global_button(self, token: str):
        for nid, node in self.nodes.items():
            if node_type(node) == "buttons":
                for button in self.buttons_for(nid, node_data(node)):
                    if token == button["token"]:
                        return nid, button
        return None, None

    def on_buttons(self, node: dict, incoming: Incoming):
        nid, data = str(node["id"]), node_data(node)
        chosen = self.resolve_button(nid, data, incoming)
        if chosen is None and incoming.button:
            other, chosen = self.resolve_global_button(incoming.button)
            if other:
                nid = other
        if chosen is not None:
            self.remember("last_choice", chosen["label"])
            self.waiting_node = None
            self.note(nid, "buttons", f"choice={chosen['id']}")
            target = next_node_id(self.graph, nid, chosen["id"])
            if target is None:
                self.finished = True
            self.run_from(target)
            return
        data = node_data(self.nodes[nid])
        buttons = self.buttons_for(nid, data)
        extra = {"keyboard": data.get("keyboard") or "inline", "columns": int(data.get("columns") or 1)}
        if incoming.text and self.bot.ai_enabled and self.bot.ai_fallback_enabled:
            self.say(self.faq_or_ai(incoming.text), buttons=buttons, node_id=nid, ai=True, **extra)
        else:
            self.events["unanswered"] += 1
            self.say(t("runtime.choose_option", self.language), buttons=buttons, node_id=nid, **extra)

    def on_question(self, node: dict, incoming: Incoming):
        nid, data = str(node["id"]), node_data(node)
        input_type = data.get("input_type") or "text"
        choices = [self.render(c) for c in data.get("choices") or []]
        attachment = incoming.attachment or {}
        variable = str(data.get("variable") or "answer")
        if input_type in MEDIA_INPUTS:
            kind = attachment.get("type")
            if not kind or kind not in MEDIA_INPUTS[input_type]:
                self.say(self.render(data.get("error_text")) or t(f"runtime.invalid_{input_type}", self.language),
                         node_id=nid, request="location" if input_type == "location" else "")
                return
            value = (f"{attachment.get('latitude')},{attachment.get('longitude')}" if kind == "location"
                     else {k: v for k, v in attachment.items() if k != "url" or v})
            if attachment.get("transcript"):
                self.vars[f"{variable}_text"] = attachment["transcript"]
            self.remember(variable, value)
            self.contact.variables = {**(self.contact.variables or {}), variable: value}
            self.waiting_node = None
            self.note(nid, "question", f"{variable}=<{kind}>")
            self.run_from(next_node_id(self.graph, nid))
            return
        value = incoming.text
        if input_type == "phone" and attachment.get("type") == "contact":
            value = attachment.get("phone_number") or ""
        if incoming.button and input_type == "choice":
            for index, choice in enumerate(choices):
                if incoming.button in (f"c{index + 1}", button_token(nid, f"c{index + 1}")):
                    value = choice
        ok, normalized = validate_input(input_type, value, choices)
        if not ok:
            message = self.render(data.get("error_text")) or t(f"runtime.invalid_{input_type}", self.language)
            self.say(message, buttons=self.choice_buttons(nid, choices) if input_type == "choice" else [], node_id=nid,
                     request="contact" if input_type == "phone" else "")
            return
        self.remember(variable, normalized)
        if variable in PERSISTENT_FIELDS:
            setattr(self.contact, PERSISTENT_FIELDS[variable], normalized[:254])
        if input_type == "phone" and not self.contact.phone:
            self.contact.phone = normalized[:32]
        if input_type == "email" and not self.contact.email:
            self.contact.email = normalized[:254]
        self.contact.variables = {**(self.contact.variables or {}), variable: normalized}
        self.waiting_node = None
        self.note(nid, "question", f"{variable}={truncate(normalized, 80)}")
        self.run_from(next_node_id(self.graph, nid))

    def choice_buttons(self, node_id: str, choices: list[str]) -> list[dict]:
        return [{"id": f"c{i + 1}", "label": c, "token": button_token(node_id, f"c{i + 1}")}
                for i, c in enumerate(choices)]

    def on_ai_chat(self, node: dict, incoming: Incoming):
        nid, data = str(node["id"]), node_data(node)
        text = (incoming.text or "").strip()
        exits = [str(w).strip().lower() for w in data.get("exit_keywords") or [] if str(w).strip()]
        if incoming.button and not text:
            other, chosen = self.resolve_global_button(incoming.button)
            if chosen is not None:
                self.waiting_node = other
                self.on_buttons(self.nodes[other], incoming)
                return
        if text.lower() in exits:
            self.waiting_node = None
            self.note(nid, "ai_chat", "exit")
            target = next_node_id(self.graph, nid, "exit")
            if target is None and "menu" in self.nodes:
                target = "menu"
            if target is None:
                self.say(t("runtime.chat_ended", self.language))
                self.finished = True
            self.run_from(target)
            return
        if not text:
            self.say(t("runtime.text_only", self.language), node_id=nid)
            return
        answer = self.ai(text, instructions=self.render(data.get("instructions")),
                         use_knowledge=data.get("use_knowledge", True))
        self.note(nid, "ai_chat", "answered")
        self.say(answer, node_id=nid, ai=True)

    def on_payment(self, node: dict, incoming: Incoming):
        nid = str(node["id"])
        text = (incoming.text or "").strip().lower()
        pay_token, cancel_token = button_token(nid, "pay"), button_token(nid, "cancel")
        if self.test and incoming.button == pay_token:
            self.note(nid, "payment", "test payment succeeded")
            self.events["payments"] += 1
            self.waiting_node = None
            self.run_from(next_node_id(self.graph, nid, "paid"))
            return
        if incoming.button == cancel_token or text in CANCEL_WORDS:
            self.waiting_node = None
            self.note(nid, "payment", "canceled")
            self.cancel_pending_order()
            target = next_node_id(self.graph, nid, "not_paid")
            if target is None:
                self.say(t("runtime.payment_canceled", self.language))
                self.finished = True
            self.run_from(target)
            return
        self.say(t("runtime.payment_reminder", self.language), node_id=nid,
                 buttons=[{"id": "cancel", "label": t("runtime.cancel", self.language), "token": cancel_token}])

    def cancel_pending_order(self):
        order_id = self.vars.pop("_order_id", None)
        if order_id and order_id != "test":
            from .models import Order

            Order.objects.filter(pk=order_id, status=Order.Status.PENDING).update(status=Order.Status.CANCELED)

    def on_payment_success(self, incoming: Incoming):
        order_id = str((incoming.payment or {}).get("order_id") or "")
        node = self.nodes.get(self.waiting_node or "")
        self.events["payments"] += 1
        if node is not None and node_type(node) == "payment" and self.vars.get("_order_id") == order_id:
            nid = str(node["id"])
            self.vars.pop("_order_id", None)
            self.waiting_node = None
            self.note(nid, "payment", f"paid order {order_id}")
            target = next_node_id(self.graph, nid, "paid")
            if target is None:
                self.say(t("runtime.payment_received", self.language))
                self.finished = True
            self.run_from(target)
            return
        self.say(t("runtime.payment_received", self.language))

    def faq_or_ai(self, text: str) -> str:
        from apps.bots import knowledge
        from apps.bots.models import FAQEntry

        matches = knowledge.match_faq(self.bot, text, 1)
        if matches and matches[0]["score"] >= FAQ_DIRECT_THRESHOLD:
            from django.db.models import F

            FAQEntry.objects.filter(pk=matches[0]["id"]).update(hits=F("hits") + 1)
            return matches[0]["answer"]
        return self.ai(text)

    def fallback(self, incoming: Incoming):
        if incoming.button:
            other, chosen = self.resolve_global_button(incoming.button)
            if chosen is not None:
                self.on_buttons(self.nodes[other], incoming)
                return
        text = (incoming.text or "").strip()
        if not text and incoming.attachment:
            self.say(t("runtime.media_not_expected", self.language))
            return
        if text and self.bot.ai_enabled and self.bot.ai_fallback_enabled:
            self.say(self.faq_or_ai(text), ai=True)
            return
        if text and self.conversation.status == "ended":
            self.restart()
            return
        self.events["unanswered"] += 1
        self.say(t("runtime.not_understood", self.language))

    # ------------------------------------------------------------------ execution
    def run_from(self, node_id: str | None):
        steps = 0
        while node_id:
            steps += 1
            if steps > self.MAX_STEPS:
                logger.warning("Loop detected in bot %s at node %s", self.bot.pk, node_id)
                self.note(node_id, "error", "loop_detected")
                break
            node = self.nodes.get(node_id)
            if node is None:
                break
            kind = node_type(node)
            handler = getattr(self, f"exec_{kind}", None)
            if handler is None:
                self.note(node_id, kind, "unsupported")
                break
            self.note(node_id, kind)
            node_id = handler(node_id, node_data(node))
        if not self.waiting_node and not self.delayed and not self.handoff:
            self.finished = True

    def exec_start(self, nid, data):
        return next_node_id(self.graph, nid)

    exec_command = exec_start

    def exec_message(self, nid, data):
        links = [{"label": self.render(b.get("label")), "url": self.render(b.get("url"))}
                 for b in data.get("link_buttons") or [] if isinstance(b, dict) and b.get("url")]
        self.say(self.render(data.get("text")), links=links, image_url=self.render(data.get("image_url")),
                 file_url=self.render(data.get("file_url")), node_id=nid)
        return next_node_id(self.graph, nid)

    def exec_buttons(self, nid, data):
        self.say(self.render(data.get("text")), buttons=self.buttons_for(nid, data), node_id=nid,
                 keyboard=data.get("keyboard") or "inline", columns=max(1, min(int(data.get("columns") or 1), 4)))
        self.set_wait(nid)
        return None

    def exec_question(self, nid, data):
        input_type = data.get("input_type") or "text"
        buttons = []
        if input_type == "choice":
            buttons = self.choice_buttons(nid, [self.render(c) for c in data.get("choices") or []])
        request = {"phone": "contact", "location": "location"}.get(input_type, "")
        self.say(self.render(data.get("text")), buttons=buttons, node_id=nid, request=request)
        self.set_wait(nid)
        return None

    def exec_condition(self, nid, data):
        name = str(data.get("variable") or "")
        value = list(self.contact.tags or []) if name == "tags" else lookup(self.context(), name)
        result = evaluate(data.get("operator") or "equals", value, self.render(data.get("value")))
        self.trace[-1]["info"] = f"{name}={truncate(str(value), 40)} → {result}"
        return next_node_id(self.graph, nid, "true" if result else "false")

    def exec_set_variable(self, nid, data):
        name = str(data.get("variable") or "")
        if name:
            self.vars[name] = self.render(data.get("value"))
        return next_node_id(self.graph, nid)

    def exec_tag(self, nid, data):
        tags = [str(x).strip()[:40] for x in data.get("tags") or [] if str(x).strip()]
        current = [str(x) for x in self.contact.tags or []]
        if (data.get("action") or "add") == "remove":
            current = [x for x in current if x.lower() not in {t_.lower() for t_ in tags}]
        else:
            current += [x for x in tags if x.lower() not in {c.lower() for c in current}]
        self.contact.tags = current[:50]
        self.trace[-1]["info"] = f"{data.get('action') or 'add'}: {', '.join(tags)}"
        return next_node_id(self.graph, nid)

    def exec_sequence(self, nid, data):
        sequence_id = str(data.get("sequence_id") or "")
        action = data.get("action") or "subscribe"
        if self.test:
            self.trace[-1]["info"] = f"test: {action} {sequence_id}"
        elif sequence_id:
            from .sequences import subscribe, unsubscribe

            (unsubscribe if action == "unsubscribe" else subscribe)(self.bot, sequence_id, self.contact)
        return next_node_id(self.graph, nid)

    def exec_ai_reply(self, nid, data):
        last = str(self.vars.get("last_input") or "")
        answer = self.ai(last or self.render(data.get("prompt")), instructions=self.render(data.get("prompt")),
                         use_knowledge=data.get("use_knowledge", True))
        if data.get("save_to"):
            self.vars[str(data["save_to"])] = answer
        if data.get("send", True):
            self.say(answer, node_id=nid, ai=True)
        return next_node_id(self.graph, nid)

    def exec_ai_chat(self, nid, data):
        intro = self.render(data.get("intro_text"))
        if intro:
            self.say(intro, node_id=nid)
        self.set_wait(nid)
        return None

    def exec_http_request(self, nid, data):
        from apps.billing.services import has_feature
        from apps.common.exceptions import AppError
        from apps.common.net import safe_request

        save_to = str(data.get("save_to") or "http_response")
        if not has_feature(self.bot.workspace, "http_request"):
            self.vars[save_to] = {"error": "feature_unavailable"}
            return next_node_id(self.graph, nid, "error")
        method = (data.get("method") or "GET").upper()
        url = self.render(data.get("url"))
        headers = {str(k): self.render(v) for k, v in (data.get("headers") or {}).items()} \
            if isinstance(data.get("headers"), dict) else {}
        body = data.get("body")
        if isinstance(body, (dict, list)):
            import json

            body = json.loads(self.render(json.dumps(body, ensure_ascii=False)) or "null")
        try:
            timeout = max(1, min(int(data.get("timeout") or 10), 20))
            response = safe_request(method, url, headers=headers, json_body=body if method != "GET" else None,
                                    timeout=timeout, max_bytes=200_000)
            try:
                payload = response.json()
            except ValueError:
                payload = truncate(response.text, 4000)
            self.vars[save_to] = {"status": response.status_code, "data": payload}
            ok = 200 <= response.status_code < 300
        except (AppError, Exception) as exc:  # noqa: BLE001 - external calls must never crash the bot
            self.vars[save_to] = {"error": str(getattr(exc, "key", exc))[:300]}
            ok = False
        self.trace[-1]["info"] = f"{method} {truncate(url, 80)} → {'ok' if ok else 'error'}"
        return next_node_id(self.graph, nid, "success" if ok else "error")

    def exec_lead(self, nid, data):
        fields = [str(f) for f in data.get("fields") or []]
        context = self.context()
        source = {**(self.contact.variables or {}), **self.vars}
        payload = {f: context.get(f, "") for f in fields} if fields else {
            k: v for k, v in source.items() if not k.startswith("_") and k not in ("last_input", "last_choice")}
        payload = {k: (v[:1000] if isinstance(v, str) else v) for k, v in payload.items()}
        self.events["leads"] += 1
        if self.test:
            self.trace[-1]["info"] = f"test lead: {payload}"
        else:
            from .services import create_lead

            create_lead(self.bot, self.contact, payload, title=self.render(data.get("title")), channel=self.channel,
                        node_id=nid, notify=bool(data.get("notify", True)))
        return next_node_id(self.graph, nid)

    def exec_payment(self, nid, data):
        try:
            amount = Decimal(self.render(data.get("amount")).replace(",", ".")).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            amount = Decimal("0")
        currency = (data.get("currency") or "XTR").upper()[:4]
        title = truncate(self.render(data.get("title")) or self.bot.name, 32, "")
        description = truncate(self.render(data.get("description")) or title, 255, "")
        if amount <= 0:
            self.trace[-1]["info"] = "invalid amount"
            return next_node_id(self.graph, nid, "not_paid")
        if data.get("text"):
            self.say(self.render(data.get("text")), node_id=nid)
        if self.test:
            self.vars["_order_id"] = "test"
            self.say(f"🧾 {title} — {amount.normalize():f} {currency}\n{description}", node_id=nid, buttons=[
                {"id": "pay", "label": t("runtime.test_pay", self.language), "token": button_token(nid, "pay")},
                {"id": "cancel", "label": t("runtime.cancel", self.language), "token": button_token(nid, "cancel")},
            ])
            self.set_wait(nid)
            return None
        provider_token = self.bot.get_payment_token() if currency != "XTR" else ""
        if self.channel != "telegram" or (currency != "XTR" and not provider_token):
            link = self.render(data.get("payment_link"))
            if link.startswith("http"):
                self.say(t("runtime.payment_link", self.language), links=[{"label": f"💳 {title}", "url": link}],
                         node_id=nid)
            else:
                self.say(t("runtime.payment_unavailable", self.language), node_id=nid)
            return next_node_id(self.graph, nid, "not_paid")
        from .models import Order

        order = Order.objects.create(
            bot=self.bot, contact=self.contact, conversation=self.conversation, channel=self.channel, title=title,
            description=description, amount=amount, currency=currency, minor_amount=minor_units(amount, currency),
            payload=uuid.uuid4().hex, provider="telegram_stars" if currency == "XTR" else "telegram_provider",
            node_id=nid,
        )
        self.vars["_order_id"] = str(order.pk)
        self.say(node_id=nid, invoice={
            "title": title, "description": description, "payload": order.payload, "currency": currency,
            "prices": [{"label": title, "amount": order.minor_amount}], "provider_token": provider_token,
            "photo_url": self.render(data.get("photo_url")),
        })
        self.set_wait(nid)
        return None

    def exec_handoff(self, nid, data):
        self.say(self.render(data.get("text")) or t("runtime.handoff", self.language), node_id=nid)
        self.handoff = True
        self.events["handoffs"] += 1
        self.vars["_notify_handoff"] = bool(data.get("notify", True))
        return None

    def exec_delay(self, nid, data):
        target = next_node_id(self.graph, nid)
        try:
            seconds = max(1, min(int(data.get("seconds") or 1), 86400))
        except (TypeError, ValueError):
            seconds = 1
        if self.test or settings.CELERY_TASK_ALWAYS_EAGER or not target:
            self.trace[-1]["info"] = f"delay {seconds}s (instant in test mode)"
            return target
        from .tasks import resume_flow

        resume_flow.apply_async(args=[str(self.conversation.pk), target], countdown=seconds)
        self.delayed = True
        return None

    def exec_end(self, nid, data):
        text = self.render(data.get("text"))
        if text:
            self.say(text, node_id=nid)
        self.finished = True
        return None

    # ------------------------------------------------------------------ persistence
    def apply_state(self):
        conversation = self.conversation
        conversation.state = {"vars": self.vars, "started": self.started}
        conversation.current_node_id = self.waiting_node or ""
        conversation.waiting = bool(self.waiting_node)
        if self.handoff:
            conversation.status = conversation.Status.HANDOFF
            conversation.needs_human = True
        elif self.finished and not self.waiting_node and not self.delayed:
            conversation.status = conversation.Status.ENDED
            conversation.ended_at = timezone.now()
        else:
            conversation.status = conversation.Status.ACTIVE
