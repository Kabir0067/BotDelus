"""
BotDelus — Django settings.

Everything is configured through environment variables (or the `.env` file next
to `manage.py`).  Local development works out of the box with SQLite, an
in-memory cache and eager Celery; Docker Compose provides PostgreSQL + Redis.
"""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .env import env, env_bool, env_float, env_int, env_list, load_env_file

BASE_DIR = Path(__file__).resolve().parent.parent
load_env_file(BASE_DIR / ".env")

TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"
ENVIRONMENT = env("ENVIRONMENT", "development")
DEBUG = env_bool("DEBUG", ENVIRONMENT == "development") and not TESTING

SECRET_KEY = env("SECRET_KEY")
if not SECRET_KEY:
    if DEBUG or TESTING or ENVIRONMENT == "development":
        SECRET_KEY = "dev-insecure-secret-key-change-me-before-production"
    else:
        raise ImproperlyConfigured("SECRET_KEY must be set in production.")

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,0.0.0.0")
if TESTING:
    ALLOWED_HOSTS.append("testserver")

APP_NAME = "BotDelus"
APP_VERSION = "1.0.0"
FRONTEND_URL = env("FRONTEND_URL", "http://localhost:5173").rstrip("/")
BACKEND_URL = env("BACKEND_URL", "http://localhost:8000").rstrip("/")
SUPPORT_EMAIL = env("SUPPORT_EMAIL", "support@botdelus.app")

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "drf_spectacular_sidecar",  # self-hosted Swagger UI / ReDoc assets (no CDN)
    "apps.common",
    "apps.accounts",
    "apps.workspaces",
    "apps.billing",
    "apps.notifications",
    "apps.ai",
    "apps.bots",
    "apps.flows",
    "apps.runtime",
    "apps.channels",
    "apps.integrations",
    "apps.analytics",
    "apps.academy",
    "apps.staff",
    "apps.wallet",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "apps.common.middleware.RequestContextMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DB_ENGINE = env("DB_ENGINE", "sqlite").lower()
if DB_ENGINE in {"postgres", "postgresql"}:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB", "botdelus"),
            "USER": env("POSTGRES_USER", "botdelus"),
            "PASSWORD": env("POSTGRES_PASSWORD", "botdelus"),
            "HOST": env("POSTGRES_HOST", "localhost"),
            "PORT": env("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": {"connect_timeout": 10},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / env("SQLITE_PATH", "db.sqlite3"),
            # Concurrency-friendly SQLite: WAL lets readers work while one writer commits, IMMEDIATE takes the write
            # lock up-front (no "database is locked" from lock upgrades), the timeout queues writers instead of failing.
            "OPTIONS": {
                "timeout": 30,
                "transaction_mode": "IMMEDIATE",
                "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA busy_timeout=30000;",
            },
        }
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
if TESTING:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

REQUIRE_EMAIL_VERIFICATION = env_bool("REQUIRE_EMAIL_VERIFICATION", True)
LOGIN_MAX_FAILED_ATTEMPTS = env_int("LOGIN_MAX_FAILED_ATTEMPTS", 5)
LOGIN_LOCKOUT_MINUTES = env_int("LOGIN_LOCKOUT_MINUTES", 15)
PASSWORD_RESET_TOKEN_MINUTES = env_int("PASSWORD_RESET_TOKEN_MINUTES", 15)

# OTP (sent only by e-mail through Gmail)
OTP_LENGTH = env_int("OTP_LENGTH", 6)
OTP_TTL_MINUTES = env_int("OTP_TTL_MINUTES", 10)
OTP_MAX_ATTEMPTS = env_int("OTP_MAX_ATTEMPTS", 5)
OTP_RESEND_COOLDOWN_SECONDS = env_int("OTP_RESEND_COOLDOWN_SECONDS", 60)
OTP_MAX_PER_HOUR = env_int("OTP_MAX_PER_HOUR", 8)

# Google Sign-In (OAuth 2.0 / OpenID Connect)
GOOGLE_CLIENT_IDS = env_list("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_ID = GOOGLE_CLIENT_IDS[0] if GOOGLE_CLIENT_IDS else ""
GOOGLE_CLIENT_SECRET = env("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI = env("GOOGLE_REDIRECT_URI", f"{FRONTEND_URL}/auth/google/callback")

# ---------------------------------------------------------------------------
# Internationalisation (English + Russian + Tajik)
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("ru", "Русский"), ("tg", "Тоҷикӣ")]
TIME_ZONE = env("TIME_ZONE", "Asia/Dushanbe")
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static / media
# ---------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if not (DEBUG or TESTING)
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
KNOWLEDGE_MAX_FILE_MB = env_int("KNOWLEDGE_MAX_FILE_MB", 10)

# ---------------------------------------------------------------------------
# REST framework / JWT / OpenAPI
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.BotDelusJWTAuthentication",
        "apps.workspaces.authentication.APIKeyAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/min",
        "user": "1200/min",
        "auth": "1000/min" if TESTING else env("THROTTLE_AUTH", "15/min"),
        "otp": "1000/min" if TESTING else env("THROTTLE_OTP", "6/min"),
        "ai": "1000/min" if TESTING else env("THROTTLE_AI", "30/min"),
        "public_chat": "1000/min" if TESTING else env("THROTTLE_PUBLIC_CHAT", "40/min"),
    },
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"]
    + (["rest_framework.renderers.BrowsableAPIRenderer"] if DEBUG else []),
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ],
    "EXCEPTION_HANDLER": "apps.common.exceptions.exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 60)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("JWT_REFRESH_DAYS", 30)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "SIGNING_KEY": env("JWT_SIGNING_KEY") or SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "BotDelus API",
    "VERSION": APP_VERSION,
    "DESCRIPTION": (
        "**BotDelus** — no-code AI bot builder. Trilingual: English / Русский / Тоҷикӣ.\n\n"
        "### Quick start\n"
        "1. `POST /api/v1/auth/register/` — a 6-digit code is e-mailed (Gmail).\n"
        "2. `POST /api/v1/auth/verify-email/` — returns `tokens.access` and `tokens.refresh`.\n"
        "3. Press **Authorize** and paste the `access` token (or use `X-API-Key`).\n"
        "4. `POST /api/v1/bots/magic/` — describe a bot in plain words and BotDelus builds it.\n\n"
        "### Headers\n"
        "* `Accept-Language: en | ru | tg` (or `?lang=tg`) — language of messages and AI answers.\n"
        "* `X-Workspace-Id: <uuid>` — active workspace (defaults to your first workspace).\n\n"
        "### Errors\n"
        "Every error has the same shape: "
        "`{\"error\": {\"code\": \"auth.invalid_credentials\", \"message\": \"...\", \"fields\": {...}, "
        "\"status\": 400, \"request_id\": \"...\"}}`\n\n"
        "---\n"
        "**BotDelus** — конструктор AI-ботов без кода. Языки: русский и английский. "
        "Передайте `Accept-Language: ru`, чтобы получать сообщения и ответы AI на русском."
    ),
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "SORT_OPERATIONS": False,
    "ENUM_GENERATE_CHOICE_DESCRIPTION": True,
    "SWAGGER_UI_SETTINGS": {
        "deepLinking": True,
        "persistAuthorization": True,
        "displayRequestDuration": True,
        "filter": True,
        "docExpansion": "none",
        "tryItOutEnabled": True,
    },
    "TAGS": [
        {"name": "Auth", "description": "Registration, login, Google Sign-In, e-mail OTP, password reset."},
        {"name": "Account", "description": "Profile, language, security events, e-mail change."},
        {"name": "Workspaces", "description": "Teams, members, invitations, API keys, audit log."},
        {"name": "Billing", "description": "Plans, subscription and usage limits."},
        {"name": "Bots", "description": "Bot lifecycle, Telegram connection, AI settings, magic builder."},
        {"name": "Knowledge", "description": "Train bots with texts, files, web pages and FAQ."},
        {"name": "Flows", "description": "Visual builder graph, node catalogue, templates, versions."},
        {"name": "Runtime", "description": "Playground, inbox (live chat), contacts, leads, broadcasts."},
        {"name": "Public", "description": "Public web-chat widget endpoints (no auth)."},
        {"name": "AI Studio", "description": "AI assistant, idea generator, text tools, own AI keys."},
        {"name": "Integrations", "description": "Google Sheets, Bitrix24, amoCRM, signed webhooks."},
        {"name": "Analytics", "description": "Dashboards, reports, AI insights, CSV export."},
        {"name": "Academy", "description": "Courses, lessons, quizzes and AI tutor."},
        {"name": "Notifications", "description": "In-app notifications."},
        {"name": "Staff", "description": "Platform administration (staff only)."},
        {"name": "Meta", "description": "Platform metadata and health."},
    ],
    "ENUM_NAME_OVERRIDES": {
        "LanguageEnum": "apps.common.i18n.LANGUAGE_CHOICES",
        "WorkspaceRoleEnum": "apps.workspaces.models.Role",
        "AssignableRoleEnum": "apps.workspaces.models.ASSIGNABLE_ROLE_CHOICES",
        "BotLanguageEnum": "apps.bots.models.Bot.Language",
        "BotStatusEnum": "apps.bots.models.Bot.Status",
        "ConversationStatusEnum": "apps.runtime.models.Conversation.Status",
        "LeadStatusEnum": "apps.bots.models.Lead.Status",
        "BroadcastStatusEnum": "apps.runtime.models.Broadcast.Status",
        "KnowledgeStatusEnum": "apps.bots.models.KnowledgeSource.Status",
        "SubscriptionStatusEnum": "apps.billing.models.Subscription.Status",
        "InvitationStatusEnum": "apps.workspaces.models.Invitation.Status",
        "ChannelEnum": "apps.common.choices.CHANNEL_CHOICES",
        "AIProviderEnum": "apps.ai.models.PLATFORM_PROVIDER_CHOICES",
        "AIStrategyEnum": "apps.common.choices.AI_STRATEGY_CHOICES",
        "AssistantModeEnum": "apps.ai.models.AssistantThread.Mode",
        "MessageRoleEnum": "apps.ai.models.AssistantMessage.Role",
        "OrderStatusEnum": "apps.runtime.models.Order.Status",
        "InvoiceStatusEnum": "apps.billing.models.Invoice.Status",
        "InvoiceProviderEnum": "apps.billing.models.Invoice.Provider",
        "SequenceSubscriptionStatusEnum": "apps.runtime.models.SequenceSubscription.Status",
        "SequenceTriggerEnum": "apps.runtime.models.Sequence.Trigger",
        "IntegrationDeliveryStatusEnum": "apps.integrations.models.IntegrationDelivery.Status",
        "IntegrationKindEnum": "apps.integrations.models.Integration.Kind",
        "ChannelKindEnum": "apps.channels.models.ChannelConnection.Kind",
        "AttachmentKindEnum": "apps.runtime.models.Attachment.Kind",
        "KnowledgeKindEnum": "apps.bots.models.KnowledgeSource.Kind",
        "NotificationKindEnum": "apps.notifications.models.Notification.Kind",
        "AICredentialProviderEnum": "apps.ai.byo.PROVIDER_CHOICES",
        "GroupModeEnum": "apps.bots.models.Bot.GroupMode",
        "TopUpStatusEnum": "apps.wallet.models.TopUpRequest.Status",
        "ReviewActionEnum": "apps.staff.views.REVIEW_ACTION_CHOICES",
    },
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "apps.common.schema.postprocess_schema",
    ],
}

# ---------------------------------------------------------------------------
# Secrets encryption (Telegram tokens, customer AI keys)
# ---------------------------------------------------------------------------
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY")

# ---------------------------------------------------------------------------
# E-mail (Gmail SMTP with an App Password, or Gmail API with OAuth refresh token)
# ---------------------------------------------------------------------------
EMAIL_HOST = env("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
EMAIL_HOST_USER = env("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD").replace(" ", "")
EMAIL_TIMEOUT = env_int("EMAIL_TIMEOUT", 20)
GMAIL_API_CLIENT_ID = env("GMAIL_API_CLIENT_ID") or GOOGLE_CLIENT_ID
GMAIL_API_CLIENT_SECRET = env("GMAIL_API_CLIENT_SECRET") or GOOGLE_CLIENT_SECRET
GMAIL_API_REFRESH_TOKEN = env("GMAIL_API_REFRESH_TOKEN")
GMAIL_API_SENDER = env("GMAIL_API_SENDER") or EMAIL_HOST_USER

EMAIL_PROVIDER = env("EMAIL_PROVIDER").lower() or (
    "smtp"
    if EMAIL_HOST_USER and EMAIL_HOST_PASSWORD
    else "gmail_api"
    if GMAIL_API_REFRESH_TOKEN
    else "console"
)
EMAIL_BACKEND = {
    "smtp": "django.core.mail.backends.smtp.EmailBackend",
    "gmail_api": "apps.notifications.backends.GmailAPIEmailBackend",
    "console": "django.core.mail.backends.console.EmailBackend",
}.get(EMAIL_PROVIDER, "django.core.mail.backends.console.EmailBackend")
EMAIL_FROM_NAME = env("EMAIL_FROM_NAME", APP_NAME)
EMAIL_FROM_ADDRESS = env("EMAIL_FROM_ADDRESS") or GMAIL_API_SENDER or EMAIL_HOST_USER or "no-reply@botdelus.app"
DEFAULT_FROM_EMAIL = f"{EMAIL_FROM_NAME} <{EMAIL_FROM_ADDRESS}>"
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# ---------------------------------------------------------------------------
# Platform AI (Groq + OpenRouter free models with automatic fallback)
# ---------------------------------------------------------------------------
GROQ_API_KEYS = env_list("GROQ_API_KEYS") or env_list("GROQ_API_KEY")
GROQ_BASE_URL = env("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
OPENROUTER_API_KEYS = env_list("OPENROUTER_API_KEYS") or env_list("OPENROUTER_API_KEY")
# Google Gemini (AI Studio key): free flash / flash-lite / pro models, also used to read payment receipts (vision)
GEMINI_API_KEYS = env_list("GEMINI_API_KEYS") or env_list("GEMINI_API_KEY")
GEMINI_BASE_URL = env("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai").rstrip("/")
if TESTING:  # tests never touch real AI providers with the developer's keys (they mock HTTP explicitly)
    GROQ_API_KEYS, OPENROUTER_API_KEYS, GEMINI_API_KEYS = [], [], []
OPENROUTER_BASE_URL = env("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
OPENROUTER_SITE_URL = env("OPENROUTER_SITE_URL", FRONTEND_URL)
OPENROUTER_APP_NAME = env("OPENROUTER_APP_NAME", APP_NAME)
AI_REQUEST_TIMEOUT = env_int("AI_REQUEST_TIMEOUT", 25)
AI_CONNECT_TIMEOUT = env_int("AI_CONNECT_TIMEOUT", 8)
AI_TOTAL_BUDGET_SECONDS = env_int("AI_TOTAL_BUDGET_SECONDS", 90)
AI_MAX_ATTEMPTS = env_int("AI_MAX_ATTEMPTS", 40)
AI_DEFAULT_MAX_TOKENS = env_int("AI_DEFAULT_MAX_TOKENS", 2048)
AI_MAX_INPUT_CHARS = env_int("AI_MAX_INPUT_CHARS", 24000)
AI_PINNED_MODELS = env_list("AI_PINNED_MODELS")  # e.g. "groq:openai/gpt-oss-120b"
AI_EXCLUDED_MODELS = env_list("AI_EXCLUDED_MODELS")
AI_MODEL_SYNC_HOURS = env_int("AI_MODEL_SYNC_HOURS", 6)
AI_USER_DAILY_LIMIT = env_int("AI_USER_DAILY_LIMIT", 300)

# One-click demo accounts with sample data (POST /auth/demo/). On by default only in development.
DEMO_MODE_ENABLED = env_bool("DEMO_MODE_ENABLED", DEBUG)
DEMO_TTL_HOURS = env_int("DEMO_TTL_HOURS", 24)
ALLOW_PRIVATE_NETWORK_URLS = env_bool("ALLOW_PRIVATE_NETWORK_URLS", False)

# ---------------------------------------------------------------------------
# Telegram
# ---------------------------------------------------------------------------
TELEGRAM_API_BASE = env("TELEGRAM_API_BASE", "https://api.telegram.org").rstrip("/")
TELEGRAM_WEBHOOK_BASE_URL = env("TELEGRAM_WEBHOOK_BASE_URL", BACKEND_URL).rstrip("/")

# Voice messages → text (Groq Whisper, free tier). Uses GROQ_API_KEYS.
VOICE_TRANSCRIBE_MODEL = env("VOICE_TRANSCRIBE_MODEL", "whisper-large-v3-turbo")
VOICE_MAX_MB = env_int("VOICE_MAX_MB", 15)
WEB_UPLOAD_MAX_MB = env_int("WEB_UPLOAD_MAX_MB", 10)

# WhatsApp Cloud API / Instagram Messaging (Meta Graph API)
META_GRAPH_VERSION = env("META_GRAPH_VERSION", "v23.0")
META_GRAPH_URL = env("META_GRAPH_URL", "https://graph.facebook.com").rstrip("/")
INSTAGRAM_GRAPH_URL = env("INSTAGRAM_GRAPH_URL", "https://graph.instagram.com").rstrip("/")

# ---------------------------------------------------------------------------
# Billing
# ---------------------------------------------------------------------------
TRIAL_DAYS = env_int("TRIAL_DAYS", 14)
TRIAL_PLAN = env("TRIAL_PLAN", "pro")
DEFAULT_PLAN = env("DEFAULT_PLAN", "free")
BILLING_CURRENCY = env("BILLING_CURRENCY", "USD")
PAYMENT_MANUAL_ENABLED = env_bool("PAYMENT_MANUAL_ENABLED", True)
PAYMENT_MANUAL_DETAILS_EN = env("PAYMENT_MANUAL_DETAILS_EN", "Bank transfer details will be provided by our team.")
PAYMENT_MANUAL_DETAILS_RU = env("PAYMENT_MANUAL_DETAILS_RU", "Реквизиты для перевода предоставит наша команда.")
PAYMENT_MANUAL_DETAILS_TG = env("PAYMENT_MANUAL_DETAILS_TG", PAYMENT_MANUAL_DETAILS_RU)

# --------------------------------------------------------------------------- wallet (money balance + coins)
WALLET_CURRENCY = env("WALLET_CURRENCY", "TJS")
# how many wallet units equal 1 unit of BILLING_CURRENCY (plans are priced in BILLING_CURRENCY)
WALLET_RATE_FROM_BILLING = env_float("WALLET_RATE_FROM_BILLING", 1.0 if BILLING_CURRENCY == WALLET_CURRENCY else 11.0)
WALLET_COINS_PER_UNIT = env_int("WALLET_COINS_PER_UNIT", 100)           # 100 coins = 1 TJS
WALLET_MIN_CONVERT_COINS = env_int("WALLET_MIN_CONVERT_COINS", 100)
WALLET_TOPUP_MIN = env_float("WALLET_TOPUP_MIN", 5)
WALLET_TOPUP_MAX = env_float("WALLET_TOPUP_MAX", 20000)
WALLET_PAYMENT_DETAILS_RU = env("WALLET_PAYMENT_DETAILS_RU", PAYMENT_MANUAL_DETAILS_RU)
WALLET_PAYMENT_DETAILS_EN = env("WALLET_PAYMENT_DETAILS_EN", PAYMENT_MANUAL_DETAILS_EN)
WALLET_PAYMENT_DETAILS_TG = env("WALLET_PAYMENT_DETAILS_TG", WALLET_PAYMENT_DETAILS_RU)
REFERRAL_REWARD_COINS = env_int("REFERRAL_REWARD_COINS", 100)            # to the person who shared the link
REFERRAL_WELCOME_COINS = env_int("REFERRAL_WELCOME_COINS", 50)           # to the newcomer
REFERRAL_DAILY_LIMIT = env_int("REFERRAL_DAILY_LIMIT", 30)
# AI receipt check: auto-approve only when EVERY rule passes; everything else goes to the Telegram group
WALLET_AI_AUTO_APPROVE = env_bool("WALLET_AI_AUTO_APPROVE", True)
WALLET_RECIPIENT_MATCH = env_list("WALLET_RECIPIENT_MATCH")              # e.g. "4417,BotDelus" — card last digits / name
WALLET_AI_MAX_AUTO_AMOUNT = env_float("WALLET_AI_MAX_AUTO_AMOUNT", 1000)
WALLET_AI_MIN_CONFIDENCE = env_float("WALLET_AI_MIN_CONFIDENCE", 0.85)
WALLET_RECEIPT_MAX_AGE_HOURS = env_int("WALLET_RECEIPT_MAX_AGE_HOURS", 72)
WALLET_TELEGRAM_BOT_TOKEN = env("WALLET_TELEGRAM_BOT_TOKEN")
WALLET_TELEGRAM_CHAT_ID = env("WALLET_TELEGRAM_CHAT_ID")
WALLET_TELEGRAM_ADMIN_IDS = env_list("WALLET_TELEGRAM_ADMIN_IDS")
PAYMENT_RECEIPT_MAX_MB = env_int("PAYMENT_RECEIPT_MAX_MB", 10)
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY")
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET")

# ---------------------------------------------------------------------------
# Cache / Celery
# ---------------------------------------------------------------------------
REDIS_URL = env("REDIS_URL")
if REDIS_URL and not TESTING:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
            "KEY_PREFIX": "botdelus",
            "TIMEOUT": 300,
        }
    }
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "botdelus"}}

CELERY_BROKER_URL = REDIS_URL or "memory://"
CELERY_RESULT_BACKEND = None
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_ALWAYS_EAGER = TESTING or not REDIS_URL
CELERY_TASK_EAGER_PROPAGATES = TESTING
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 4
CELERY_TASK_TIME_LIMIT = 300
CELERY_TASK_SOFT_TIME_LIMIT = 240
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    "ai-sync-models": {"task": "apps.ai.tasks.sync_models", "schedule": AI_MODEL_SYNC_HOURS * 3600.0},
    "billing-expire-trials": {"task": "apps.billing.tasks.expire_subscriptions", "schedule": 3600.0},
    "accounts-cleanup-otp": {"task": "apps.accounts.tasks.cleanup_otp_codes", "schedule": 86400.0},
    "runtime-cleanup": {"task": "apps.runtime.tasks.cleanup_runtime_data", "schedule": 86400.0},
    "runtime-scheduler": {"task": "apps.runtime.tasks.run_scheduler", "schedule": 60.0},
}
EMAIL_ASYNC = env_bool("EMAIL_ASYNC", bool(REDIS_URL)) and not TESTING

# ---------------------------------------------------------------------------
# CORS / CSRF / security
# ---------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:3000")
CORS_ALLOW_ALL_ORIGINS = env_bool("CORS_ALLOW_ALL_ORIGINS", False)
CORS_ALLOW_HEADERS = [
    "accept",
    "accept-language",
    "authorization",
    "content-type",
    "origin",
    "user-agent",
    "x-api-key",
    "x-workspace-id",
    "x-request-id",
]
CORS_EXPOSE_HEADERS = ["X-Request-ID", "Content-Language", "Content-Disposition", "Retry-After"]
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", f"{BACKEND_URL},{FRONTEND_URL}")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
if not DEBUG and not TESTING:
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", False)
    SESSION_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)
    CSRF_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)
    SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 0)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_LEVEL = env("LOG_LEVEL", "INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "%(asctime)s %(levelname)s [%(name)s] %(message)s"},
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "standard"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "botdelus": {"handlers": ["console"], "level": "CRITICAL" if TESTING else LOG_LEVEL, "propagate": False},
        "httpx": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

# --------------------------------------------------------------------------- error monitoring (optional)
SENTRY_DSN = (env("SENTRY_DSN") or "").strip()
if SENTRY_DSN and not SENTRY_DSN.lower().startswith(("http://", "https://")):
    warnings.warn("SENTRY_DSN is not a valid http(s) DSN — Sentry disabled.")
    SENTRY_DSN = ""
if SENTRY_DSN and not TESTING:
    try:
        import sentry_sdk
        from sentry_sdk.integrations.celery import CeleryIntegration
        from sentry_sdk.integrations.django import DjangoIntegration

        sentry_sdk.init(
            dsn=SENTRY_DSN, environment=ENVIRONMENT, release=f"botdelus@{APP_VERSION}",
            integrations=[DjangoIntegration(), CeleryIntegration()],
            traces_sample_rate=env_float("SENTRY_TRACES_SAMPLE_RATE", 0.1),
            send_default_pii=False,  # never ship user e-mails, tokens or chat texts to a third party
        )
    except ImportError:  # pragma: no cover
        import warnings

        warnings.warn("SENTRY_DSN is set but sentry-sdk is not installed (pip install sentry-sdk[django])")
