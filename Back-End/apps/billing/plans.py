from decimal import Decimal

from apps.common.i18n import L

BASE_FEATURES = ["telegram", "web_widget", "knowledge", "analytics", "ai_insights", "handoff", "magic_builder",
                 "payments", "voice"]
PRO_FEATURES = BASE_FEATURES + ["broadcasts", "http_request", "api_access", "custom_ai", "remove_branding", "team",
                                "sequences", "integrations", "whatsapp", "instagram", "groups"]
BUSINESS_FEATURES = PRO_FEATURES + ["priority_support", "advanced_analytics"]

FEATURE_LABELS = {
    "telegram": L("Telegram bots", "Telegram-боты", "Ботҳои Telegram"),
    "web_widget": L("Website chat widget", "Чат-виджет для сайта", "Виджети чат барои сайт"),
    "knowledge": L("Knowledge base training", "Обучение на базе знаний", "Омӯзиш дар пойгоҳи дониш"),
    "analytics": L("Analytics dashboard", "Панель аналитики", "Панели аналитика"),
    "ai_insights": L("AI reports & insights", "AI-отчёты и рекомендации", "Ҳисобот ва тавсияҳои AI"),
    "handoff": L("Live chat with operators", "Живой чат с операторами", "Чати зинда бо операторҳо"),
    "magic_builder": L("AI bot builder", "AI-конструктор ботов", "Конструктори AI-и ботҳо"),
    "broadcasts": L("Broadcast messages", "Рассылки", "Паҳнкунии паёмҳо"),
    "http_request": L("HTTP / API integrations", "HTTP / API-интеграции", "Интегратсияҳои HTTP / API"),
    "api_access": L("Developer API keys", "API-ключи для разработчиков", "Калидҳои API барои таҳиягарон"),
    "custom_ai": L("Your own AI keys (OpenAI, Claude, Gemini…)", "Свои AI-ключи (OpenAI, Claude, Gemini…)", "Калидҳои AI-и худатон (OpenAI, Claude, Gemini…)"),
    "remove_branding": L("No BotDelus branding", "Без брендинга BotDelus", "Бе брендинги BotDelus"),
    "team": L("Team collaboration", "Командная работа", "Кори даставӣ"),
    "priority_support": L("Priority support", "Приоритетная поддержка", "Дастгирии аввалиндараҷа"),
    "advanced_analytics": L("Advanced analytics", "Расширенная аналитика", "Аналитикаи васеъ"),
    "payments": L("Payments in bots (Telegram Stars & cards)", "Оплата в ботах (Telegram Stars и карты)", "Пардохт дар ботҳо (Telegram Stars ва кортҳо)"),
    "voice": L("Voice messages understood as text", "Голосовые сообщения превращаются в текст", "Паёмҳои овозӣ ба матн табдил меёбанд"),
    "sequences": L("Auto-funnels (drip sequences)", "Автоворонки (цепочки сообщений)", "Автоворонкаҳо (занҷири паёмҳо)"),
    "integrations": L("Google Sheets, Bitrix24, amoCRM, webhooks", "Google Sheets, Bitrix24, amoCRM, вебхуки", "Google Sheets, Bitrix24, amoCRM, вебхукҳо"),
    "whatsapp": L("WhatsApp channel", "Канал WhatsApp", "Канали WhatsApp"),
    "instagram": L("Instagram Direct channel", "Канал Instagram Direct", "Канали Instagram Direct"),
    "groups": L("Bots in Telegram groups", "Боты в группах Telegram", "Ботҳо дар гурӯҳҳои Telegram"),
}

DEFAULT_PLANS = [
    {
        "code": "free",
        "name": L("Free", "Бесплатный", "Ройгон"),
        "description": L("Everything you need to launch your first bots.", "Всё, чтобы запустить первых ботов.", "Ҳама чиз барои оғози ботҳои аввал."),
        "price_monthly": Decimal("0"),
        "max_bots": 3,
        "max_messages_month": 2000,
        "max_ai_requests_month": 500,
        "max_knowledge_sources": 10,
        "max_members": 2,
        "features": BASE_FEATURES,
        "sort_order": 1,
    },
    {
        "code": "pro",
        "name": L("Pro", "Pro", "Pro"),
        "description": L("For growing businesses that automate sales and support.",
                         "Для растущего бизнеса: автоматизация продаж и поддержки.",
                         "Барои тиҷорати рушдёбанда: автоматизатсияи фурӯш ва дастгирӣ."),
        "price_monthly": Decimal("19"),
        "max_bots": 15,
        "max_messages_month": 50000,
        "max_ai_requests_month": 15000,
        "max_knowledge_sources": 100,
        "max_members": 10,
        "features": PRO_FEATURES,
        "sort_order": 2,
    },
    {
        "code": "business",
        "name": L("Business", "Business", "Business"),
        "description": L("High volume, teams and priority support.", "Большие объёмы, команды и приоритетная поддержка.", "Ҳаҷми калон, дастаҳо ва дастгирии аввалиндараҷа."),
        "price_monthly": Decimal("79"),
        "max_bots": 100,
        "max_messages_month": 500000,
        "max_ai_requests_month": 150000,
        "max_knowledge_sources": 1000,
        "max_members": 50,
        "features": BUSINESS_FEATURES,
        "sort_order": 3,
    },
]


def seed_plans():
    from .models import Plan

    for data in DEFAULT_PLANS:
        Plan.objects.update_or_create(code=data["code"], defaults={k: v for k, v in data.items() if k != "code"})
