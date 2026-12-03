"""Magic builder: plain-language description → complete bot (flow, texts, FAQ, AI instructions).

The model only produces a small, strictly validated *spec*; the graph itself is
compiled deterministically, so the result is always a valid, publishable flow.
"""
from __future__ import annotations

import re

from apps.common.i18n import L, localized
from apps.common.text import truncate
from apps.flows.builder import LEAD_FIELDS, FlowBuilder
from apps.flows.nodes import CURRENCIES

from .prompts import BUILDER_PROMPT, IDENTITY_RULE, LANGUAGE_NAMES
from .router import AIUnavailableError
from .services import json_validator, run_completion

ITEM_TYPES = {"info", "faq", "lead", "ai", "link", "contact", "payment", "handoff", "catalog", "booking", "quiz"}
URL_RE = re.compile(r"^https?://\S+$")
MAX_MENU = 8
SPEC_KEYS = ("name", "description", "welcome_message", "menu_prompt", "system_prompt", "menu", "faq", "lead_success")


def _payment_fields(raw: dict, label: str) -> dict:
    """Validated product/price for a payment item (Telegram Stars by default)."""
    currency = str(raw.get("currency") or "XTR").upper().strip()
    if currency not in CURRENCIES:
        currency = "XTR"
    try:
        amount = float(str(raw.get("amount") or "").replace(",", ".").strip())
    except ValueError:
        amount = 0
    if amount <= 0:
        amount = 100
    amount = int(round(amount)) if currency == "XTR" else round(amount, 2)
    title = re.sub(r"[^\w\s.,!?+()%-]", "", str(raw.get("title") or label), flags=re.UNICODE).strip()
    return {"title": truncate(title or label, 32, ""), "amount": max(1, amount) if currency == "XTR" else amount,
            "currency": currency}


def _products(raw: dict) -> list[dict]:
    items = []
    for product in raw.get("products") or []:
        if not isinstance(product, dict) or not str(product.get("name") or "").strip():
            continue
        name = truncate(str(product["name"]).strip(), 60, "")
        price = _payment_fields({"amount": product.get("price"), "currency": product.get("currency") or raw.get("currency"),
                                 "title": name}, name)
        items.append({"name": name, "price": price["amount"], "currency": price["currency"], "title": price["title"],
                      "description": truncate(str(product.get("description") or "").strip(), 500),
                      "has_price": bool(str(product.get("price") or "").strip())})
        if len(items) == 10:
            break
    return items


def _quiz(raw: dict) -> list[dict]:
    questions = []
    for item in raw.get("questions") or []:
        if not isinstance(item, dict) or not str(item.get("question") or "").strip():
            continue
        options = [truncate(str(o).strip(), 40, "") for o in item.get("options") or [] if str(o).strip()][:6]
        if len(options) < 2:
            continue
        questions.append({"question": truncate(str(item["question"]).strip(), 300), "options": options})
        if len(questions) == 6:
            break
    return questions


def normalize_spec(data: dict, language: str) -> dict:
    menu = []
    for index, raw in enumerate(data.get("menu") or []):
        if not isinstance(raw, dict) or not str(raw.get("label", "")).strip():
            continue
        kind = raw.get("type") if raw.get("type") in ITEM_TYPES else "info"
        url = str(raw.get("url") or "").strip()
        if kind == "link" and not URL_RE.match(url):
            kind = "info"
        fields = [f for f in (raw.get("fields") or []) if f in LEAD_FIELDS][:5] or ["name", "phone"]
        label = truncate(str(raw["label"]).strip(), 28, "")
        item = {
            "id": f"opt{len(menu) + 1}",
            "label": label,
            "type": kind,
            "content": truncate(str(raw.get("content") or "").strip(), 1500),
            "url": url,
            "fields": fields if kind == "lead" else [],
        }
        if kind == "payment":
            item.update(_payment_fields(raw, label))
        elif kind == "catalog":
            item["products"] = _products(raw)
            item["checkout"] = "payment" if raw.get("checkout") == "payment" else "lead"
            if not item["products"]:
                item["type"] = "info"
        elif kind == "booking":
            item["services"] = [truncate(str(x).strip(), 40, "") for x in raw.get("services") or [] if str(x).strip()][:8]
        elif kind == "quiz":
            item["questions"] = _quiz(raw)
            if not item["questions"]:
                item["type"], item["fields"] = "lead", fields
        menu.append(item)
        if len(menu) == MAX_MENU:
            break
    if not menu:
        raise ValueError("spec has no menu items")
    faq = [{"q": truncate(str(i["q"]), 250), "a": truncate(str(i["a"]), 1000)}
           for i in data.get("faq") or [] if isinstance(i, dict) and i.get("q") and i.get("a")][:12]
    name = truncate(str(data.get("name") or "").strip(), 40, "") or localized(L("My bot", "Мой бот"), language)
    return {
        "name": name,
        "description": truncate(str(data.get("description") or "").strip(), 300),
        "welcome_message": truncate(str(data.get("welcome_message") or "").strip(), 1000)
        or localized(L("Hi, {{first_name}}! 👋", "Здравствуйте, {{first_name}}! 👋"), language),
        "menu_prompt": truncate(str(data.get("menu_prompt") or "").strip(), 300)
        or localized(L("How can I help? 👇", "Чем могу помочь? 👇"), language),
        "system_prompt": truncate(str(data.get("system_prompt") or "").strip(), 3000),
        "menu": menu,
        "faq": faq,
        "lead_success": truncate(str(data.get("lead_success") or "").strip(), 600)
        or localized(L("Thank you! We'll contact you soon ✅", "Спасибо! Мы скоро свяжемся с вами ✅"), language),
    }


def compile_spec(spec: dict, language: str) -> dict:
    b = FlowBuilder(language)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=spec["welcome_message"])
    menu = b.add("buttons", node_id="menu", text=spec["menu_prompt"],
                 buttons=[{"id": item["id"], "label": item["label"]} for item in spec["menu"]])
    b.chain(start, welcome, menu)
    back = localized(L("Type /menu to return to the menu.", "Напишите /menu, чтобы вернуться в меню."), language)
    for item in spec["menu"]:
        kind, handle = item["type"], item["id"]
        if kind in ("info", "contact"):
            node = b.add("message", text=item["content"] or item["label"])
            b.link(menu, node, handle)
            b.link(node, menu)
        elif kind == "link":
            node = b.add("message", text=item["content"] or item["label"],
                         link_buttons=[{"label": item["label"], "url": item["url"]}])
            b.link(menu, node, handle)
            b.link(node, menu)
        elif kind in ("faq", "ai"):
            intro = f"{item['content']} {back}".strip() if item["content"] else back
            node = b.add("ai_chat", intro_text=intro, use_knowledge=True, instructions="",
                         exit_keywords=["/menu", "menu", "меню"])
            b.link(menu, node, handle)
            b.link(node, menu, "exit")
        elif kind == "lead":
            questions = b.lead_questions(item["fields"])
            lead = b.add("lead", title=item["label"], fields=item["fields"], notify=True)
            done = b.add("message", text=item["content"] or spec["lead_success"])
            b.link(menu, questions[0], handle)
            b.chain(questions[-1], lead, done, menu)
        elif kind == "payment":
            pay = b.add("payment", title=item.get("title") or item["label"], description=item["content"][:255],
                        amount=str(item.get("amount") or 100), currency=item.get("currency") or "XTR")
            thanks = b.add("message", text=localized(L("Payment received — thank you! 🎉 We'll be in touch shortly.",
                                                       "Оплата получена — спасибо! 🎉 Скоро свяжемся с вами."), language))
            b.link(menu, pay, handle)
            b.link(pay, thanks, "paid")
            b.link(thanks, menu)
            b.link(pay, menu, "not_paid")
        elif kind == "handoff":
            node = b.add("handoff", text=item["content"] or localized(
                L("Connecting you with a manager — please wait a moment 🙌",
                  "Соединяю с менеджером — подождите, пожалуйста 🙌"), language), notify=True)
            b.link(menu, node, handle)
        elif kind == "catalog":
            _compile_catalog(b, menu, item, spec, language)
        elif kind == "booking":
            _compile_booking(b, menu, item, spec, language)
        elif kind == "quiz":
            _compile_quiz(b, menu, item, spec, language)
    return b.build()


def _price_text(product: dict, language: str) -> str:
    if not product.get("has_price"):
        return ""
    if product["currency"] == "XTR":
        return f"{product['price']} ⭐"
    return f"{product['price']:g} {product['currency']}" if isinstance(product["price"], float) else f"{product['price']} {product['currency']}"


def _compile_catalog(b: FlowBuilder, menu: str, item: dict, spec: dict, language: str) -> None:
    """Products as buttons → card → order (payment in Telegram, or an order request that works on every channel)."""
    tr = lambda en, ru: localized(L(en, ru), language)  # noqa: E731
    buttons = [{"id": f"p{i + 1}", "label": truncate(p["name"], 28, "")} for i, p in enumerate(item["products"])]
    buttons.append({"id": "back", "label": tr("⬅️ Menu", "⬅️ Меню")})
    catalog = b.add("buttons", text=item["content"] or tr("Choose a product 👇", "Выберите товар 👇"), buttons=buttons)
    b.link(menu, catalog, item["id"])
    b.link(catalog, menu, "back")
    for index, product in enumerate(item["products"]):
        price = _price_text(product, language)
        card_text = f"**{product['name']}**" + (f" — {price}" if price else "") + (
            f"\n{product['description']}" if product["description"] else "")
        if item["checkout"] == "payment" and product.get("has_price"):
            pay = b.add("payment", title=product["title"], description=product["description"][:255] or product["name"],
                        amount=str(product["price"]), currency=product["currency"], text=card_text)
            thanks = b.add("message", text=tr("Payment received — thank you! 🎉 We'll prepare your order.",
                                              "Оплата получена — спасибо! 🎉 Готовим ваш заказ."))
            b.link(catalog, pay, f"p{index + 1}")
            b.link(pay, thanks, "paid")
            b.link(thanks, menu)
            b.link(pay, catalog, "not_paid")
        else:
            card = b.add("message", text=card_text)
            chosen = b.add("set_variable", variable="product", value=product["name"])
            questions = b.lead_questions(["name", "phone"])
            lead = b.add("lead", title=tr(f"Order: {product['name']}", f"Заказ: {product['name']}"),
                         fields=["product", "name", "phone"], notify=True)
            done = b.add("message", text=spec["lead_success"])
            b.link(catalog, card, f"p{index + 1}")
            b.chain(card, chosen, questions[0])
            b.chain(questions[-1], lead, done, menu)


def _compile_booking(b: FlowBuilder, menu: str, item: dict, spec: dict, language: str) -> None:
    """Service choice → date/time → name → phone → booking request."""
    tr = lambda en, ru: localized(L(en, ru), language)  # noqa: E731
    steps = []
    if item.get("services"):
        steps.append(b.add("question", text=item["content"] or tr("Which service would you like? 👇", "Какая услуга вас интересует? 👇"),
                           variable="service", input_type="choice", choices=item["services"]))
    contact = b.lead_questions(["date", "name", "phone"])  # already chained internally
    b.chain(*steps, contact[0])
    steps += contact
    lead = b.add("lead", title=item["label"], fields=(["service"] if item.get("services") else []) + ["date", "name", "phone"],
                 notify=True)
    done = b.add("message", text=tr("✅ You're booked! We'll confirm the time shortly.",
                                    "✅ Вы записаны! Скоро подтвердим время."))
    b.link(menu, steps[0], item["id"])
    b.chain(steps[-1], lead, done, menu)


def _compile_quiz(b: FlowBuilder, menu: str, item: dict, spec: dict, language: str) -> None:
    """Multiple-choice questions → contact details → lead with all answers."""
    tr = lambda en, ru: localized(L(en, ru), language)  # noqa: E731
    intro = b.add("message", text=item["content"] or tr("A few quick questions — it takes 30 seconds ⏱",
                                                        "Пара быстрых вопросов — займёт 30 секунд ⏱"))
    steps = [intro]
    variables = []
    for index, q in enumerate(item["questions"]):
        variable = f"answer_{index + 1}"
        variables.append(variable)
        steps.append(b.add("question", text=q["question"], variable=variable, input_type="choice", choices=q["options"]))
    contact = b.lead_questions(["name", "phone"])  # already chained internally
    b.chain(*steps, contact[0])
    steps += contact
    lead = b.add("lead", title=item["label"], fields=[*variables, "name", "phone"], notify=True)
    done = b.add("message", text=spec["lead_success"])
    b.link(menu, intro, item["id"])
    b.chain(steps[-1], lead, done, menu)


def merge_spec(current: dict, changes: dict, language: str) -> dict:
    """Apply an agent's partial changes to a spec. `menu` replaces the list, `faq` is appended."""
    merged = dict(current)
    for key in SPEC_KEYS:
        if key not in changes or changes[key] in (None, ""):
            continue
        if key == "faq":
            existing = {item["q"].strip().lower() for item in merged.get("faq", [])}
            merged["faq"] = list(merged.get("faq", [])) + [
                i for i in changes["faq"] if isinstance(i, dict) and str(i.get("q", "")).strip().lower() not in existing]
        else:
            merged[key] = changes[key]
    return normalize_spec(merged, language)


def spec_summary(spec: dict) -> dict:
    """Compact view of a spec for UI cards and the agent context."""
    return {"name": spec.get("name", ""), "menu": [{"label": i["label"], "type": i["type"]} for i in spec.get("menu", [])],
            "faq": len(spec.get("faq", []))}


def spec_from_template(description: str, language: str) -> tuple[dict, str]:
    from apps.flows.templates import TEMPLATES, match_templates

    template = (match_templates(description, limit=1) or [TEMPLATES[4]])[0]
    head = re.split(r"[.:;,!?\n—–-]", description.strip(), maxsplit=1)[0].strip() if description.strip() else ""
    if len(head) > 40:
        head = head[:40].rsplit(" ", 1)[0]
    return {
        "name": head or localized(template["name"], language),
        "description": truncate(description, 300),
        "system_prompt": "",
        "faq": [],
    }, template["slug"]


def generate_spec(description: str, *, language: str, user=None, workspace=None) -> tuple[dict | None, str]:
    """Returns (spec, source) where source is 'ai' or the fallback template slug."""
    base = json_validator(required=("name", "menu"))

    def validator(text: str) -> dict:
        return normalize_spec(base(text), language)

    system = BUILDER_PROMPT.format(language_name=LANGUAGE_NAMES[language]) + "\n" + IDENTITY_RULE
    try:
        result = run_completion(
            [{"role": "system", "content": system}, {"role": "user", "content": truncate(description, 4000)}],
            feature="magic_builder", workspace=workspace, user=user, temperature=0.6, max_tokens=4000,
            validator=validator,
        )
        return result.parsed, "ai"
    except AIUnavailableError:
        spec, slug = spec_from_template(description, language)
        return spec, f"template:{slug}"
