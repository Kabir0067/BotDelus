from django.urls import path

from . import views

urlpatterns = [
    path("analytics/overview/", views.OverviewView.as_view(), name="analytics-overview"),
    path("analytics/ai-usage/", views.AIUsageView.as_view(), name="analytics-ai-usage"),
    path("analytics/bots/<uuid:bot_id>/", views.BotReportView.as_view(), name="analytics-bot"),
    path("analytics/bots/<uuid:bot_id>/insights/", views.BotInsightsView.as_view(), name="analytics-bot-insights"),
]
