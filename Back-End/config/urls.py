from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from apps.wallet.views import telegram_review_webhook as wallet_review_webhook
from apps.common.views import health
from apps.billing.payment_views import stripe_webhook
from apps.channels.views import meta_webhook
from apps.runtime.views_public import telegram_webhook, widget_script

admin.site.site_header = "BotDelus Admin"
admin.site.site_title = "BotDelus Admin"
admin.site.index_title = "BotDelus platform"

api_v1 = [
    path("auth/", include("apps.accounts.urls")),
    path("", include("apps.common.urls")),
    path("", include("apps.workspaces.urls")),
    path("", include("apps.billing.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.ai.urls")),
    path("", include("apps.bots.urls")),
    path("", include("apps.flows.urls")),
    path("", include("apps.runtime.urls")),
    path("", include("apps.channels.urls")),
    path("", include("apps.integrations.urls")),
    path("", include("apps.analytics.urls")),
    path("", include("apps.academy.urls")),
    path("", include("apps.wallet.urls")),
    path("staff/", include("apps.staff.urls")),
]

urlpatterns = [
    path("", RedirectView.as_view(url="/api/docs/", permanent=False)),
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/v1/", include(api_v1)),
    path("webhooks/telegram/<uuid:bot_id>/", telegram_webhook, name="telegram-webhook"),
    path("webhooks/meta/<uuid:connection_id>/", meta_webhook, name="meta-webhook"),
    path("webhooks/stripe/", stripe_webhook, name="stripe-webhook"),
    path("webhooks/wallet-telegram/<str:secret>/", wallet_review_webhook, name="wallet-review-webhook"),
    path("widget/<uuid:bot_id>.js", widget_script, name="widget-script"),
]
