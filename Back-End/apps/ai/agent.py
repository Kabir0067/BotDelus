"""BotDelus Architect — a conversational agent that designs, builds, connects and launches a bot end to end.

The model only *plans* (a reply plus structured actions). Every action is executed and validated by the platform,
so the outcome is always a real, valid, publishable bot. Secrets (bot tokens) go straight to the server, are stored
encrypted and are never shown to the model. If AI is unavailable the agent degrades to a deterministic wizard that
still builds, connects and launches the bot.
"""
from __future__ import annotations

import json
import logging
import re
import uuid

from django.utils import timezone

from apps.common.i18n import tr as i18n_tr
from apps.common.encryption import decrypt_secret, encrypt_secret
from apps.common.exceptions import AppError
from apps.common.text import extract_json, truncate

from .builder import compile_spec, generate_spec, merge_spec, spec_summary
from .models import AgentSession
from .prompts import AGENT_PROMPT, IDENTITY_RULE, LANGUAGE_NAMES
from .router import AIUnavailableError
from .services import run_completion

logger = logging.getLogger("botdelus.ai.agent")

TOKEN_IN_TEXT = re.compile(r"\b\d{5,15}:[A-Za-z0-9_-]{30,64}\b")
SECRET_FIELDS = ("telegram_token", "payment_token")
ACTION_TYPES = ("build", "update_spec", "add_faq", "add_knowledge", "publish")
MAX_MESSAGES = 200
HISTORY = 14
PUBLISH_WORDS = ("publish", "launch", "go live", "skip", "опублик", "запуст", "пропуст", "без telegram", "без телеграм")
SPEC_LABELS = {
    "name": ("name", "название", "ном"), "welcome_message": ("greeting", "приветствие", "паёми хушомадед"),
    "menu_prompt": ("menu text", "текст меню", "матни меню"), "system_prompt": ("AI instructions", "инструкции AI", "дастурҳои AI"),
    "menu": ("menu", "меню", "меню"), "faq": ("FAQ", "FAQ", "FAQ"), "lead_success": ("thank-you text", "благодарность", "паёми ташаккур"),
}
EXAMPLES = {
    "en": ["☕ Coffee shop: menu, table booking and delivery", "🦷 Dental clinic: services, prices and booking",
           "👗 Clothing store: catalog and orders", "🎓 Online school: courses and a free trial lesson"],
    "ru": ["☕ Кофейня: меню, бронь столиков и доставка", "🦷 Стоматология: услуги, цены и запись",
           "👗 Магазин одежды: каталог и заказы", "🎓 Онлайн-школа: курсы и пробный урок"],
    "tg": ["☕ Қаҳвахона: меню, брон кардани миз ва расонидан", "🦷 Дандонпизишкӣ: хизматрасониҳо, нархҳо ва сабти қабул",
           "👗 Мағозаи либос: каталог ва фармоишҳо", "🎓 Мактаби онлайн: курсҳо ва дарси озмоишии ройгон"],
}


# --------------------------------------------------------------------------- helpers
def _message(role: str, content: str, *, actions=None, ask=None, quick_replies=None, source: str = "ai") -> dict:
    return {"id": uuid.uuid4().hex, "role": role, "content": content, "actions": actions or [], "ask": ask,
            "quick_replies": quick_replies or [], "source": source, "created_at": timezone.now().isoformat()}


def _card(kind: str, status: str, title: str, detail: str = "", **data) -> dict:
    return {"type": kind, "status": status, "title": title, "detail": detail, "data": data}


def live_bot(session: AgentSession):
    bot = session.bot
    if bot is None or bot.deleted_at is not None or bot.workspace_id != session.workspace_id:
        return None
    return bot


def telegram_link(bot) -> str:
    return f"https://t.me/{bot.telegram_username}" if bot.telegram_connected and bot.telegram_username else ""


def _validate_plan(text: str) -> dict:
    data = extract_json(text)
    if not isinstance(data, dict) or not str(data.get("reply") or "").strip():
        raise ValueError("agent reply is missing")
    actions = [a for a in (data.get("actions") or []) if isinstance(a, dict) and a.get("type") in ACTION_TYPES]
    ask = data.get("ask")
    if isinstance(ask, dict) and ask.get("field") in SECRET_FIELDS:
        ask = {"field": ask["field"], "kind": "secret", "label": truncate(str(ask.get("label") or ""), 300)}
    else:
        ask = None
    quick = [truncate(str(q).strip(), 80, "") for q in (data.get("quick_replies") or []) if str(q).strip()][:4]
    facts = data.get("facts") if isinstance(data.get("facts"), dict) else {}
    return {"reply": truncate(str(data["reply"]).strip(), 3000), "actions": actions[:6], "ask": ask,
            "quick_replies": quick, "facts": facts}


# --------------------------------------------------------------------------- session lifecycle
def greeting(session: AgentSession, ui_lang: str) -> dict:
    bot = live_bot(session)
    if bot is not None:
        text = i18n_tr(
            f"I'm connected to **{bot.name}** 🤖\n\nTell me what to change or add — buttons, texts, payments, "
            "answers — and I'll do it myself. I can also connect Telegram and publish the bot.",
            f"Я подключён к боту **{bot.name}** 🤖\n\nСкажите, что изменить или добавить — кнопки, тексты, "
            "оплату, ответы на вопросы, — и я всё сделаю сам. Могу также подключить Telegram и опубликовать бота.",
            ui_lang,
            tg=f"Ман ба боти **{bot.name}** пайваст шудам 🤖\n\nБигӯед чӣ тағйир ё илова кунам — тугмаҳо, матнҳо, "
            "пардохт, посух ба саволҳо — ва ман худам ҳамаашро иҷро мекунам. Инчунин метавонам Telegram-ро пайваст ва ботро нашр кунам.",
        )
        quick = (
            ["Добавь вопросы и ответы", "Добавь оплату", "Подключи Telegram", "Опубликуй бота"] if ui_lang == "ru" else
            ["Саволу ҷавоб илова кун", "Пардохт илова кун", "Telegram-ро пайваст кун", "Ботро нашр кун"] if ui_lang == "tg" else
            ["Add Q&A", "Add a payment", "Connect Telegram", "Publish the bot"]
        )
    else:
        text = i18n_tr(
            "Hi! I'm **BotDelus Architect** — an AI agent that builds your bot for you 🤖\n\n"
            "Tell me about your business in 1–2 sentences: what you sell or which services you offer, and what "
            "the bot should do — collect requests, answer questions, sell, book clients.\n\n"
            "I'll do the rest: scenario, texts, FAQ, AI instructions, Telegram connection and launch.",
            "Привет! Я **BotDelus Architect** — AI-агент, который сам соберёт вашего бота 🤖\n\n"
            "Расскажите о бизнесе в 1–2 предложениях: что вы продаёте или какие услуги оказываете и что должен "
            "делать бот — принимать заявки, отвечать на вопросы, продавать, записывать клиентов.\n\n"
            "Остальное я сделаю сам: сценарий, тексты, FAQ, AI-инструкции, подключение Telegram и запуск.",
            ui_lang,
            tg="Салом! Ман **BotDelus Architect** ҳастам — агенти AI, ки боти шуморо пурра худаш месозад 🤖\n\n"
            "Дар бораи тиҷорататон бо 1–2 ҷумла нақл кунед: чӣ мефурӯшед ё кадом хизматрасониҳо доред ва бот чӣ кор кунад.\n\n"
            "Боқимондаашро худам иҷро мекунам: сенария, матнҳо, FAQ, дастурҳои AI, пайвасти Telegram ва оғоз.",
        )
        quick = EXAMPLES.get(ui_lang, EXAMPLES["en"])
    return _message("assistant", text, quick_replies=quick, source="system")


def start_session(*, user, workspace, language: str, ui_lang: str, bot=None) -> AgentSession:
    session = AgentSession.objects.create(user=user, workspace=workspace, bot=bot,
                                          language=bot.language if bot is not None and bot.language in ("en", "ru", "tg")
                                          else language, title=bot.name if bot is not None else "")
    session.messages = [greeting(session, ui_lang)]
    session.save(update_fields=["messages", "updated_at"])
    return session


def session_payload(session: AgentSession) -> dict:
    from apps.bots.models import FAQEntry, KnowledgeSource
    from apps.flows.services import get_flow

    from .services import platform_status

    bot = live_bot(session)
    bot_data = None
    if bot is not None:
        bot_data = {"id": str(bot.pk), "name": bot.name, "status": bot.status, "is_live": bot.is_live,
                    "telegram_username": bot.telegram_username if bot.telegram_connected else "",
                    "telegram_link": telegram_link(bot), "card_payments": bool(bot.telegram_payment_token_encrypted),
                    "blocks": len(get_flow(bot).graph.get("nodes", []))}
    has_knowledge = bool(bot) and (FAQEntry.objects.filter(bot=bot).exists()
                                   or KnowledgeSource.objects.filter(bot=bot).exists())
    progress = [
        {"code": "understand", "done": bool(session.facts) or bot is not None},
        {"code": "build", "done": bot is not None},
        {"code": "knowledge", "done": has_knowledge},
        {"code": "telegram", "done": bool(bot) and bot.telegram_connected},
        {"code": "publish", "done": bool(bot) and bot.is_live},
    ]
    ask = None
    for message in reversed(session.messages):
        if message["role"] == "assistant":
            ask = message.get("ask")
            break
    if ask and ask.get("field") == "telegram_token" and bot is not None and bot.telegram_connected:
        ask = None
    return {
        "id": str(session.pk), "title": session.title, "language": session.language, "bot": bot_data,
        "design": spec_summary(session.spec) if session.spec else None, "progress": progress, "ask": ask,
        "messages": session.messages[-100:], "ai_available": platform_status()["enabled"],
        "created_at": session.created_at, "updated_at": session.updated_at,
    }


# --------------------------------------------------------------------------- action executor
class Executor:
    def __init__(self, session: AgentSession, user, ui_lang: str, request=None):
        self.session = session
        self.user = user
        self.ui_lang = ui_lang
        self.request = request
        self.cards: list[dict] = []
        self.built = False

    # -- utils
    def tr(self, en: str, ru: str, tg: str | None = None) -> str:
        return i18n_tr(en, ru, self.ui_lang, tg=tg)

    @property
    def bot(self):
        return live_bot(self.session)

    def require_bot(self):
        bot = self.bot
        if bot is None:
            raise AppError("agent.bot_required")
        return bot

    def telegram_ask(self) -> dict:
        return {"field": "telegram_token", "kind": "secret",
                "label": self.tr("Paste the token from @BotFather", "Вставьте токен от @BotFather")}

    def run(self, action: dict):
        kind = action.get("type")
        handler = getattr(self, f"do_{kind}", None)
        if handler is None:
            return
        try:
            handler(action)
        except AppError as exc:
            self.cards.append(_card(kind, "error", self.tr("Step failed", "Шаг не выполнен"), exc.message(self.ui_lang)))
        except (ValueError, KeyError, TypeError) as exc:
            logger.warning("Agent action %s rejected: %s", kind, exc)
            self.cards.append(_card(kind, "error", self.tr("Step failed", "Шаг не выполнен"),
                                    self.tr("The design was incomplete — please rephrase the request.",
                                            "Дизайн получился неполным — переформулируйте запрос.")))
        except Exception:  # pragma: no cover - defensive
            logger.exception("Agent action %s crashed", kind)
            self.cards.append(_card(kind, "error", self.tr("Step failed", "Шаг не выполнен"),
                                    self.tr("Unexpected error — please try again.", "Непредвиденная ошибка — попробуйте ещё раз.")))

    def _add_faq_items(self, bot, items) -> int:
        from apps.bots import knowledge
        from apps.bots.models import FAQEntry
        from apps.bots.services import add_faq

        existing = {q.strip().lower() for q in FAQEntry.objects.filter(bot=bot).values_list("question", flat=True)}
        added = 0
        for item in items[:20]:
            if not isinstance(item, dict):
                continue
            q, a = str(item.get("q") or "").strip(), str(item.get("a") or "").strip()
            if q and a and q.lower() not in existing:
                add_faq(bot, truncate(q, 500), truncate(a, 3000), bump=False)
                existing.add(q.lower())
                added += 1
        if added:
            knowledge.bump_version(bot.pk)
        return added

    # -- actions
    def do_build(self, action: dict):
        from apps.billing.services import require_feature
        from apps.bots.services import create_bot
        from apps.flows.services import get_flow, save_draft
        from apps.flows.templates import template_graph

        session = self.session
        require_feature(session.workspace, "magic_builder")
        brief = truncate(str(action.get("brief") or "").strip(), 3500)
        if session.facts:
            brief = f"{brief}\n\nKnown facts: {json.dumps(session.facts, ensure_ascii=False)[:1500]}".strip()
        if len(brief) < 5:
            raise AppError("agent.empty_message")
        lang = session.language
        current = self.bot
        if current is not None and not action.get("force"):
            flow = get_flow(current)
            if session.flow_revision is None or flow.revision != session.flow_revision:
                self.cards.append(_card("build", "skipped", self.tr("Waiting for your confirmation", "Жду подтверждения"),
                                        self.tr("Rebuilding replaces the current scenario, including manual edits. "
                                                "Confirm and I'll rebuild it.",
                                                "Пересборка заменит текущий сценарий, включая ручные правки. "
                                                "Подтвердите — и я пересоберу.")))
                return
        spec, source = generate_spec(brief, language=lang, user=self.user, workspace=session.workspace)
        if source == "ai":
            graph = compile_spec(spec, lang)
        else:
            graph = template_graph(source.split(":", 1)[1], lang)
        bot = self.bot
        created = bot is None
        if created:
            bot = create_bot(session.workspace, self.user, name=spec["name"], description=spec.get("description", ""),
                             language=lang, graph=graph, system_prompt=spec.get("system_prompt", ""),
                             request=self.request)
            session.bot = bot
        else:
            save_draft(bot, graph, self.user)
            if spec.get("system_prompt"):
                bot.system_prompt = spec["system_prompt"]
                bot.save(update_fields=["system_prompt", "updated_at"])
        faq_added = self._add_faq_items(bot, spec.get("faq", []))
        session.spec = spec if source == "ai" else None
        session.flow_revision = get_flow(bot).revision
        if not session.title:
            session.title = bot.name
        self.built = True
        blocks = len(graph.get("nodes", []))
        menu = [i["label"] for i in spec.get("menu", [])]
        title = (self.tr(f"Bot “{bot.name}” created", f"Бот «{bot.name}» создан") if created
                 else self.tr("Scenario rebuilt", "Сценарий пересобран"))
        detail = self.tr(f"Blocks: {blocks} · FAQ: {faq_added}", f"Блоков: {blocks} · FAQ: {faq_added}")
        if source != "ai":
            detail += self.tr(" · from a template (AI unavailable)", " · по шаблону (AI недоступен)")
        self.cards.append(_card("build", "done", title, detail, bot_id=str(bot.pk), menu=menu, source=source))
        self._connect_pending_token()

    def do_update_spec(self, action: dict):
        from apps.flows.services import get_flow, save_draft

        session = self.session
        bot = self.require_bot()
        if not session.spec:
            raise AppError("agent.spec_missing")
        flow = get_flow(bot)
        if session.flow_revision is not None and flow.revision != session.flow_revision and not action.get("force"):
            self.cards.append(_card("update_spec", "skipped", self.tr("Waiting for your confirmation", "Жду подтверждения"),
                                    self.tr("The scenario was edited manually in the builder — confirm and I'll apply the "
                                            "changes (manual edits will be replaced).",
                                            "Сценарий меняли вручную в конструкторе — подтвердите, и я применю изменения "
                                            "(ручные правки будут заменены).")))
            return
        changes = action.get("changes") if isinstance(action.get("changes"), dict) else {}
        changed = [k for k in SPEC_LABELS if k in changes and changes[k] not in (None, "", [])]
        if not changed:
            return
        spec = merge_spec(session.spec, changes, session.language)
        save_draft(bot, compile_spec(spec, session.language), self.user)
        fields = []
        if "name" in changed and spec["name"] != bot.name:
            bot.name = spec["name"]
            fields.append("name")
        if "system_prompt" in changed:
            bot.system_prompt = spec["system_prompt"]
            fields.append("system_prompt")
        if fields:
            bot.save(update_fields=[*fields, "updated_at"])
        if "faq" in changed:
            self._add_faq_items(bot, changes["faq"] if isinstance(changes["faq"], list) else [])
        session.spec = spec
        session.flow_revision = get_flow(bot).revision
        lang_idx = {"en": 0, "ru": 1, "tg": 2}.get(self.ui_lang, 0)
        labels = ", ".join(SPEC_LABELS[k][lang_idx] for k in changed)
        self.cards.append(_card("update_spec", "done", self.tr("Scenario updated", "Сценарий обновлён"),
                                self.tr(f"Changed: {labels}", f"Изменено: {labels}"),
                                menu=[i["label"] for i in spec["menu"]]))

    def do_add_faq(self, action: dict):
        bot = self.require_bot()
        items = action.get("items") if isinstance(action.get("items"), list) else []
        added = self._add_faq_items(bot, items)
        if added:
            self.cards.append(_card("add_faq", "done", self.tr(f"FAQ: +{added}", f"FAQ: +{added}"),
                                    self.tr("The bot will answer these questions.", "Бот будет отвечать на эти вопросы.")))

    def do_add_knowledge(self, action: dict):
        from apps.bots.services import add_text_source

        bot = self.require_bot()
        content = str(action.get("content") or "").strip()
        if len(content) < 10:
            return
        title = truncate(str(action.get("title") or "").strip(), 200, "") or self.tr("Business facts", "Факты о бизнесе")
        add_text_source(bot, self.user, title=title, content=truncate(content, 20000))
        self.cards.append(_card("add_knowledge", "done", self.tr("Knowledge base updated", "База знаний пополнена"), title))

    def do_publish(self, action: dict):
        from apps.flows.services import publish

        bot = self.require_bot()
        try:
            version, info = publish(bot, self.user, language=self.session.language, request=self.request)
        except AppError as exc:
            if exc.key == "flows.invalid":
                errors = (exc.extra.get("validation") or {}).get("errors") or []
                detail = "; ".join(e.get("message", "") for e in errors[:3])
                self.cards.append(_card("publish", "error", self.tr("Not published yet", "Пока не опубликован"), detail))
                return
            raise
        bot.refresh_from_db()
        link = telegram_link(bot)
        detail = self.tr(f"Version {version.number}", f"Версия {version.number}")
        webhook = info.get("webhook") or {}
        if webhook.get("ok") is False:
            detail += self.tr(f" · Telegram webhook: {webhook.get('error')}", f" · вебхук Telegram: {webhook.get('error')}")
        self.cards.append(_card("publish", "done", self.tr("Bot is live 🚀", "Бот запущен 🚀"), detail, link=link))

    # -- secrets (never passed to the model)
    def secret(self, field: str, value: str):
        from apps.bots.services import connect_telegram
        from apps.bots.telegram import valid_token_format

        value = (value or "").strip()
        try:
            if field == "telegram_token":
                if not valid_token_format(value):
                    raise AppError("telegram.invalid_token")
                bot = self.bot
                if bot is None:
                    self.session.state = {**self.session.state, "pending_telegram_token": encrypt_secret(value)}
                    self.cards.append(_card("telegram", "pending", self.tr("Token saved", "Токен сохранён"),
                                            self.tr("I'll connect it right after the bot is built.",
                                                    "Подключу его сразу после сборки бота.")))
                    return
                info = connect_telegram(bot, value, user=self.user, request=self.request)
                bot.refresh_from_db()
                self.cards.append(_card("telegram", "done",
                                        self.tr(f"Telegram connected: @{info.get('username')}",
                                                f"Telegram подключён: @{info.get('username')}"),
                                        link=telegram_link(bot)))
            elif field == "payment_token":
                bot = self.require_bot()
                if len(value) < 10:
                    raise AppError("agent.payment_token_invalid")
                bot.set_payment_token(value)
                bot.save(update_fields=["telegram_payment_token_encrypted", "updated_at"])
                self.cards.append(_card("payments", "done", self.tr("Card payments enabled", "Оплата картами включена")))
        except AppError as exc:
            self.cards.append(_card("telegram" if field == "telegram_token" else "payments", "error",
                                    self.tr("Not connected", "Не подключено"), exc.message(self.ui_lang)))

    def _connect_pending_token(self):
        encrypted = self.session.state.get("pending_telegram_token")
        if not encrypted or self.bot is None:
            return
        state = dict(self.session.state)
        state.pop("pending_telegram_token", None)
        self.session.state = state
        self.secret("telegram_token", decrypt_secret(encrypted))

    # -- deterministic follow-ups
    def after_secret(self) -> tuple[str, dict | None, list[str]]:
        bot = self.bot
        last = self.cards[-1] if self.cards else None
        if last is None:
            return self.tr("Send the token again, please.", "Отправьте токен ещё раз, пожалуйста."), self.telegram_ask(), []
        if last["status"] == "error":
            ask = self.telegram_ask() if last["type"] == "telegram" else {
                "field": "payment_token", "kind": "secret", "label": self.tr("Provider token", "Токен провайдера")}
            return (self.tr(f"{last['detail']}\n\nCheck the token and send it again.",
                            f"{last['detail']}\n\nПроверьте токен и отправьте ещё раз."), ask, [])
        if last["type"] == "telegram" and last["status"] == "pending":
            return (self.tr("🔒 Token saved securely. Now tell me about your business and I'll build the bot.",
                            "🔒 Токен сохранён в зашифрованном виде. Теперь расскажите о бизнесе — и я соберу бота.",
                            "🔒 Токен бехатар захира шуд. Акнун дар бораи тиҷорататон нақл кунед — ботро месозам."),
                    None, EXAMPLES.get(self.ui_lang, EXAMPLES["en"]))
        if last["type"] == "payments":
            return (self.tr("💳 Card payments are on. Want me to add a product with a price to the menu?",
                            "💳 Оплата картами включена. Добавить в меню товар или услугу с ценой?"), None,
                    [self.tr("Yes, add a product", "Да, добавь товар"), self.tr("Not now", "Пока нет")])
        if bot is not None and not bot.is_live:
            self.do_publish({})
            bot.refresh_from_db()
        link = telegram_link(bot) if bot else ""
        if bot is not None and bot.is_live:
            text = self.tr(f"✅ Telegram is connected and your bot is **live**!\n\nOpen it: [{link}]({link}) and press "
                           "Start. What shall we improve next?",
                           f"✅ Telegram подключён, и ваш бот **уже работает**!\n\nОткройте: [{link}]({link}) и нажмите "
                           "«Start». Что улучшим дальше?")
        else:
            text = self.tr("✅ Telegram is connected. Say “publish” when you're ready to go live.",
                           "✅ Telegram подключён. Напишите «опубликуй», когда будете готовы к запуску.")
        return text, None, [self.tr("Add a payment", "Добавь оплату"), self.tr("Add Q&A", "Добавь вопросы и ответы"),
                            self.tr("Make the greeting friendlier", "Сделай приветствие теплее")]

    def autopilot(self, ask, quick):
        bot = self.bot
        if (self.built and bot is not None and not bot.telegram_connected and ask is None
                and not self.session.state.get("pending_telegram_token")):
            ask = self.telegram_ask()
            if not quick:
                quick = [self.tr("Publish without Telegram for now", "Пока опубликуй без Telegram"),
                         self.tr("What else can you add?", "Что ещё можно добавить?")]
        return ask, quick

    def fallback(self, text: str, reason: str = "") -> tuple[str, dict | None, list[str]]:
        """Deterministic wizard used when AI is unavailable — still builds, connects and launches."""
        bot = self.bot
        low = text.lower()
        if bot is None:
            if len(text) >= 12:
                self.run({"type": "build", "brief": text})
                bot = self.bot
                if bot is not None:
                    return (self.tr(f"Done! I've built **{bot.name}** from your description ✨\n\nNow let's launch it in "
                                    "Telegram: open @BotFather → /newbot → choose a name and a username ending in “bot” "
                                    "→ copy the token and paste it below.",
                                    f"Готово! Я собрал бота **{bot.name}** по вашему описанию ✨\n\nТеперь запустим его в "
                                    "Telegram: откройте @BotFather → /newbot → придумайте имя и username с окончанием "
                                    "«bot» → скопируйте токен и вставьте ниже."),
                            self.telegram_ask(), [self.tr("Publish without Telegram for now", "Пока опубликуй без Telegram")])
                return self.tr("I couldn't build the bot. Please try again.", "Не получилось собрать бота. Попробуйте ещё раз."), None, []
            return (self.tr("Tell me about your business in a sentence or two — what you offer and what the bot should do.",
                            "Расскажите о бизнесе в одном-двух предложениях: что вы предлагаете и что должен делать бот.",
                            "Дар бораи тиҷорататон бо як-ду ҷумла нақл кунед: чӣ пешниҳод мекунед ва бот чӣ кор кунад."),
                    None, EXAMPLES.get(self.ui_lang, EXAMPLES["en"]))
        if any(word in low for word in PUBLISH_WORDS):
            self.run({"type": "publish"})
            bot.refresh_from_db()
            if bot.is_live:
                link = telegram_link(bot)
                return (self.tr("🚀 The bot is live!" + (f" Open it: [{link}]({link})" if link else
                                                       " Test it in the playground or add the website widget."),
                                "🚀 Бот запущен!" + (f" Откройте: [{link}]({link})" if link else
                                                    " Проверьте его в тест-площадке или добавьте виджет на сайт.")),
                        None if bot.telegram_connected else self.telegram_ask(), [])
            return self.tr("Publishing failed — see the details above.", "Опубликовать не удалось — подробности выше."), None, []
        if reason == "not_configured":
            note = self.tr("To change the bot from your words I need AI: the administrator should add GROQ_API_KEYS or "
                           "OPENROUTER_API_KEYS to the server .env. Until then, edit texts and buttons in the builder.",
                           "Чтобы менять бота по вашим словам, мне нужен AI: администратор должен добавить GROQ_API_KEYS "
                           "или OPENROUTER_API_KEYS в .env сервера. Пока тексты и кнопки можно править в конструкторе.")
        else:
            note = self.tr("AI is busy right now — send this request again in a minute, or edit it in the builder.",
                           "AI сейчас перегружен — повторите запрос через минуту или внесите правку в конструкторе.")
        if not bot.telegram_connected:
            return (note + "\n\n" + self.tr("To launch in Telegram, paste the token from @BotFather below.",
                                             "Чтобы запустить бота в Telegram, вставьте ниже токен от @BotFather."),
                    self.telegram_ask(), [self.tr("Publish without Telegram for now", "Пока опубликуй без Telegram")])
        return note, None, []


# --------------------------------------------------------------------------- one conversation turn
def _plan(session: AgentSession, user, ui_lang: str, events: list[str]) -> dict:
    from apps.flows.services import get_flow

    bot = live_bot(session)
    bot_state = None
    if bot is not None:
        flow = get_flow(bot)
        bot_state = {"name": bot.name, "telegram": f"@{bot.telegram_username}" if bot.telegram_connected else "not connected",
                     "published": bot.is_live, "blocks": len(flow.graph.get("nodes", [])),
                     "card_payments": bool(bot.telegram_payment_token_encrypted),
                     "edited_manually": session.flow_revision is not None and flow.revision != session.flow_revision,
                     "designed_by_agent": bool(session.spec)}
    state = {"bot": bot_state, "design": session.spec, "facts": session.facts, "events": events}
    system = (AGENT_PROMPT.format(reply_language=LANGUAGE_NAMES[ui_lang], bot_language=LANGUAGE_NAMES[session.language])
              + "\n" + IDENTITY_RULE + "\n\nCURRENT STATE (JSON):\n" + json.dumps(state, ensure_ascii=False)[:12000])
    history = []
    for message in session.messages[-HISTORY:]:
        if message["role"] not in ("user", "assistant") or not message.get("content"):
            continue
        text = message["content"]
        if message["role"] == "assistant" and message.get("actions"):
            text += "\n[results: " + "; ".join(f"{a['type']}={a['status']}: {a['title']}" for a in message["actions"]) + "]"
        history.append({"role": message["role"], "content": truncate(text, 2500)})
    result = run_completion([{"role": "system", "content": system}, *history], feature="agent",
                            workspace=session.workspace, user=user, temperature=0.4, max_tokens=1800,
                            validator=_validate_plan)
    return result.parsed


def handle_turn(session: AgentSession, user, *, content: str = "", secret: dict | None = None, ui_lang: str = "en",
                request=None) -> AgentSession:
    ex = Executor(session, user, ui_lang, request)
    text = (content or "").strip()
    detected = TOKEN_IN_TEXT.search(text) if text else None
    if detected:  # a token pasted into the chat never reaches the model or the history
        text = TOKEN_IN_TEXT.sub("🔒 •••", text)

    if secret:
        label = {"telegram_token": ex.tr("🔒 Telegram bot token sent", "🔒 Токен Telegram-бота отправлен"),
                 "payment_token": ex.tr("🔒 Payment provider token sent", "🔒 Токен платёжного провайдера отправлен")}
        session.messages.append(_message("user", label.get(secret["field"], "🔒")))
        ex.secret(secret["field"], secret["value"])
    elif text:
        session.messages.append(_message("user", truncate(text, 4000)))
        if detected:
            ex.secret("telegram_token", detected.group(0))
    if not session.title and text and not detected:
        session.title = truncate(text, 80)

    only_secret = bool(secret) or (detected is not None and text.replace("🔒 •••", "").strip(" .,:;") == "")
    source = "ai"
    if only_secret:
        reply, ask, quick = ex.after_secret()
        source = "system"
    else:
        events = [f"{c['type']}={c['status']}: {c['title']} {c['detail']}".strip() for c in ex.cards]
        try:
            plan = _plan(session, user, ui_lang, events)
            for action in plan["actions"]:
                ex.run(action)
            facts = {str(k)[:40]: truncate(str(v), 300) for k, v in plan["facts"].items() if k and v}
            if facts:
                session.facts = dict(list({**session.facts, **facts}.items())[:25])
            reply, ask, quick = plan["reply"], plan["ask"], plan["quick_replies"]
        except AIUnavailableError as exc:
            reply, ask, quick = ex.fallback(text, getattr(exc, "reason", ""))
            source = "offline"
        except AppError as exc:
            if exc.key != "ai.daily_limit":
                raise
            reply, ask, quick = ex.fallback(text)
            reply = f"{exc.message(ui_lang)}\n\n{reply}"
            source = "offline"
        ask, quick = ex.autopilot(ask, quick)
        if ask and ask["field"] == "telegram_token" and ex.bot is not None and ex.bot.telegram_connected:
            ask = None

    session.messages.append(_message("assistant", reply, actions=ex.cards, ask=ask, quick_replies=quick, source=source))
    session.messages = session.messages[-MAX_MESSAGES:]
    session.save()
    return session
