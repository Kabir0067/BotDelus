from django.urls import path

from . import views

urlpatterns = [
    path("bots/<uuid:bot_id>/channels/", views.ChannelListView.as_view(), name="bot-channels"),
    path("bots/<uuid:bot_id>/channels/<uuid:channel_id>/", views.ChannelDetailView.as_view(), name="bot-channel"),
]
