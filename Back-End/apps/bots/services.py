"""Bot lifecycle: creation (blank / template / magic AI), Telegram connection, knowledge, duplication."""
from __future__ import annotations

import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.billing.services import check_limit, require_feature
from apps.common.exceptions import AppError
from apps.common.i18n import L, localized
from apps.common.net import validate_public_url
from apps.workspaces.services import audit

from . import knowledge
from .models import Bot, FAQEntry, KnowledgeSource
from .telegram import TelegramClient, TelegramError, valid_token_format

logger = logging.getLogger("botdelus.bots")
ALLOWED_FILE_EXT = (".pdf", ".docx", ".txt", ".md", ".csv", ".json", ".html", ".htm", ".tsv", ".xml", ".yaml", ".yml")


# --------------------------------------------------------------------------- creation
@transaction.atomic
def create_bot(workspace, user, *, name: str, description: str = "", language: str = "en", graph: dict | None = None,
               request=None, **fields) -> Bot:
    from apps.flows.graph import empty_graph
    from apps.flows.models import Flow

    check_limit(workspace, "bots", Bot.objects.alive().filter(workspace=workspace).count())
    bot = Bot.objects.create(workspace=workspace, created_by=user, name=name[:120], description=description,
                             language=language, **fields)
    Flow.objects.create(bot=bot, graph=graph or empty_graph(), updated_by=user)
    audit(workspace, user, "bot.created", bot, request, name=bot.name)
    return bot


def create_from_template(workspace, user, *, slug: str, language: str, name: str = "", request=None) -> Bot:
    from apps.flows.templates import get_template, template_graph

    from apps.flows.templates import template_extras

    template = get_template(slug)
    if template is None:
        raise AppError("flows.template_not_found", 404)
    extras = template_extras(slug, language)
    bot = create_bot(workspace, user, name=name or localized(template["name"], language),
                     description=localized(template["description"], language), language=language,
                     graph=template_graph(slug, language), system_prompt=extras["system_prompt"], request=request)
    for item in extras["faq"]:
        add_faq(bot, item["q"], item["a"], bump=False)
    if extras["faq"]:
        knowledge.bump_version(bot.pk)
    return bot


def create_from_description(workspace, user, *, description: str, language: str, name: str = "",
                            request=None, fallback_template: str = "") -> tuple[Bot, str]:
    from apps.ai.builder import compile_spec, generate_spec
    from apps.flows.templates import get_template, template_graph

    require_feature(workspace, "magic_builder")
    check_limit(workspace, "bots", Bot.objects.alive().filter(workspace=workspace).count())
    spec, source = generate_spec(description, language=language, user=user, workspace=workspace)
    if source != "ai" and fallback_template and get_template(fallback_template):
        source = f"template:{fallback_template}"
    graph = compile_spec(spec, language) if source == "ai" else template_graph(source.split(":", 1)[1], language)
    bot = create_bot(workspace, user, name=name or spec["name"], description=spec.get("description", ""),
                     language=language, graph=graph, system_prompt=spec.get("system_prompt", ""), request=request)
    for item in spec.get("faq", []):
        add_faq(bot, item["q"], item["a"], bump=False)
    if spec.get("faq"):
        knowledge.bump_version(bot.pk)
    return bot, source


@transaction.atomic
def duplicate_bot(bot: Bot, user, request=None) -> Bot:
    from apps.flows.models import Flow

    copy = create_bot(
        bot.workspace, user, name=f"{bot.name} (copy)"[:120], description=bot.description, language=bot.language,
        graph=Flow.objects.get(bot=bot).graph, request=request, avatar_url=bot.avatar_url, web_settings=bot.web_settings,
        ai_enabled=bot.ai_enabled, ai_mode=bot.ai_mode, ai_credential=bot.ai_credential, ai_model=bot.ai_model,
        system_prompt=bot.system_prompt, ai_temperature=bot.ai_temperature, ai_max_tokens=bot.ai_max_tokens,
        ai_fallback_enabled=bot.ai_fallback_enabled, ai_use_knowledge=bot.ai_use_knowledge,
        ai_strategy=bot.ai_strategy,
    )
    FAQEntry.objects.bulk_create([
        FAQEntry(bot=copy, question=f.question, answer=f.answer, terms=f.terms, is_active=f.is_active)
        for f in bot.faq_entries.all()
    ])
    for source in bot.knowledge_sources.filter(status=KnowledgeSource.Status.READY):
        clone = KnowledgeSource.objects.create(bot=copy, kind=source.kind, title=source.title, url=source.url,
                                               file_name=source.file_name, content=source.content, created_by=user)
        knowledge.index_source(clone)
    return copy


# --------------------------------------------------------------------------- telegram
def webhook_url(bot: Bot) -> str:
    return f"{settings.TELEGRAM_WEBHOOK_BASE_URL}/webhooks/telegram/{bot.pk}/"


def verify_telegram_token(token: str) -> dict:
    token = (token or "").strip()
    if not valid_token_format(token):
        raise AppError("telegram.invalid_token", field="token")
    try:
        info = TelegramClient(token).get_me()
    except TelegramError as exc:
        raise AppError("telegram.invalid_token", field="token") from exc
    if not info.get("is_bot"):
        raise AppError("telegram.invalid_token", field="token")
    return info


def ensure_webhook(bot: Bot) -> tuple[bool, str]:
    if not bot.telegram_connected:
        return False, "not_connected"
    if not settings.TELEGRAM_WEBHOOK_BASE_URL.startswith("https://"):
        error = "TELEGRAM_WEBHOOK_BASE_URL must be a public HTTPS URL"
        Bot.objects.filter(pk=bot.pk).update(webhook_active=False, last_webhook_error=error)
        bot.webhook_active, bot.last_webhook_error = False, error
        return False, error
    client = TelegramClient(bot.get_telegram_token())
    try:
        client.set_webhook(webhook_url(bot), bot.webhook_secret)
        from .telegram_profile import sync as sync_profile

        sync_profile(bot)  # command menu + descriptions; a failure here never blocks the webhook
        bot.webhook_active, bot.last_webhook_error = True, ""
    except TelegramError as exc:
        bot.webhook_active, bot.last_webhook_error = False, exc.description[:500]
    Bot.objects.filter(pk=bot.pk).update(webhook_active=bot.webhook_active, last_webhook_error=bot.last_webhook_error)
    return bot.webhook_active, bot.last_webhook_error


def remove_webhook(bot: Bot):
    if not bot.telegram_token_encrypted:
        return
    try:
        TelegramClient(bot.get_telegram_token()).delete_webhook()
    except TelegramError:
        logger.info("deleteWebhook failed for bot %s", bot.pk)
    Bot.objects.filter(pk=bot.pk).update(webhook_active=False)


def connect_telegram(bot: Bot, token: str, user=None, request=None) -> dict:
    require_feature(bot.workspace, "telegram")
    info = verify_telegram_token(token)
    if Bot.objects.alive().filter(telegram_bot_id=info["id"]).exclude(pk=bot.pk).exists():
        raise AppError("telegram.already_connected", 409)
    if bot.telegram_connected and bot.telegram_bot_id != info["id"]:
        remove_webhook(bot)
    import secrets

    bot.set_telegram_token(token)
    bot.telegram_bot_id = info["id"]
    bot.telegram_username = info.get("username", "")
    bot.telegram_connected_at = timezone.now()
    bot.webhook_secret = secrets.token_urlsafe(32)
    bot.save(update_fields=["telegram_token_encrypted", "telegram_bot_id", "telegram_username",
                            "telegram_connected_at", "webhook_secret", "updated_at"])
    if bot.is_live:
        ensure_webhook(bot)
    audit(bot.workspace, user, "bot.telegram_connected", bot, request, username=bot.telegram_username)
    return info


def disconnect_telegram(bot: Bot, user=None, request=None):
    remove_webhook(bot)
    bot.telegram_token_encrypted = ""
    bot.telegram_bot_id = None
    bot.telegram_username = ""
    bot.telegram_connected_at = None
    bot.webhook_active = False
    bot.save(update_fields=["telegram_token_encrypted", "telegram_bot_id", "telegram_username",
                            "telegram_connected_at", "webhook_active", "updated_at"])
    audit(bot.workspace, user, "bot.telegram_disconnected", bot, request)


def delete_bot(bot: Bot, user=None, request=None):
    remove_webhook(bot)
    bot.status = Bot.Status.PAUSED
    bot.telegram_bot_id = None
    bot.deleted_at = timezone.now()
    bot.save(update_fields=["status", "telegram_bot_id", "deleted_at", "updated_at"])
    audit(bot.workspace, user, "bot.deleted", bot, request, name=bot.name)


# --------------------------------------------------------------------------- knowledge
def _check_source_limit(bot: Bot):
    check_limit(bot.workspace, "knowledge_sources", bot.knowledge_sources.count())


def add_text_source(bot: Bot, user, *, title: str, content: str) -> KnowledgeSource:
    _check_source_limit(bot)
    source = KnowledgeSource.objects.create(bot=bot, kind=KnowledgeSource.Kind.TEXT, title=title[:200],
                                            content=content, created_by=user)
    knowledge.index_source(source)
    source.refresh_from_db()
    return source


def add_url_source(bot: Bot, user, *, url: str, title: str = "") -> KnowledgeSource:
    _check_source_limit(bot)
    validate_public_url(url)
    source = KnowledgeSource.objects.create(bot=bot, kind=KnowledgeSource.Kind.URL, title=(title or url)[:200],
                                            url=url, created_by=user)
    from .tasks import index_url_source

    transaction.on_commit(lambda: index_url_source.delay(str(source.pk)))
    return source


def add_file_source(bot: Bot, user, *, uploaded, title: str = "") -> KnowledgeSource:
    _check_source_limit(bot)
    name = uploaded.name or "file"
    if not name.lower().endswith(ALLOWED_FILE_EXT):
        raise AppError("knowledge.unsupported_file", field="file")
    if uploaded.size > settings.KNOWLEDGE_MAX_FILE_MB * 1024 * 1024:
        raise AppError("knowledge.file_too_large", field="file", mb=settings.KNOWLEDGE_MAX_FILE_MB)
    try:
        text = knowledge.extract_file(name, uploaded.read())
    except Exception as exc:
        logger.info("Could not extract %s: %s", name, exc)
        raise AppError("knowledge.extract_failed", field="file") from exc
    if not text.strip():
        raise AppError("knowledge.empty_content", field="file")
    source = KnowledgeSource.objects.create(bot=bot, kind=KnowledgeSource.Kind.FILE, title=(title or name)[:200],
                                            file_name=name[:255], content=text, created_by=user)
    knowledge.index_source(source)
    source.refresh_from_db()
    return source


def add_faq(bot: Bot, question: str, answer: str, *, bump: bool = True) -> FAQEntry:
    entry = FAQEntry.objects.create(bot=bot, question=question[:500], answer=answer,
                                    terms=knowledge.faq_terms(question))
    if bump:
        knowledge.bump_version(bot.pk)
    return entry
