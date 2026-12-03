from django.urls import path

from . import views, views_public

B = "bots/<uuid:bot_id>/"
C = B + "conversations/<uuid:conversation_id>/"
P = "public/bots/<uuid:bot_id>/"

urlpatterns = [
    path(B + "playground/", views.PlaygroundView.as_view(), name="bot-playground"),
    path(B + "conversations/", views.ConversationListView.as_view(), name="bot-conversations"),
    path(C, views.ConversationDetailView.as_view(), name="bot-conversation"),
    path(C + "reply/", views.ConversationReplyView.as_view(), name="bot-conversation-reply"),
    path(C + "resolve/", views.ConversationResolveView.as_view(), name="bot-conversation-resolve"),
    path(C + "takeover/", views.ConversationTakeoverView.as_view(), name="bot-conversation-takeover"),
    path(B + "broadcasts/", views.BroadcastListCreateView.as_view(), name="bot-broadcasts"),
    path(B + "broadcasts/audience/", views.AudiencePreviewView.as_view(), name="bot-broadcast-audience"),
    path(B + "broadcasts/<uuid:broadcast_id>/cancel/", views.BroadcastCancelView.as_view(), name="bot-broadcast-cancel"),
    path(B + "orders/", views.OrderListView.as_view(), name="bot-orders"),
    path(B + "orders/<uuid:order_id>/", views.OrderDetailView.as_view(), name="bot-order"),
    path(B + "orders/<uuid:order_id>/refund/", views.OrderRefundView.as_view(), name="bot-order-refund"),
    path(B + "sequences/", views.SequenceListView.as_view(), name="bot-sequences"),
    path(B + "sequences/<uuid:sequence_id>/", views.SequenceDetailView.as_view(), name="bot-sequence"),
    path(B + "sequences/<uuid:sequence_id>/subscribers/", views.SequenceSubscribersView.as_view(),
         name="bot-sequence-subscribers"),
    path(B + "attachments/", views.AttachmentListView.as_view(), name="bot-attachments"),
    path(B + "attachments/<uuid:attachment_id>/download/", views.AttachmentDownloadView.as_view(),
         name="bot-attachment-download"),
    path(B + "events/", views.BotEventListView.as_view(), name="bot-events"),
    path(P + "config/", views_public.WidgetConfigView.as_view(), name="public-widget-config"),
    path(P + "chat/", views_public.WidgetChatView.as_view(), name="public-widget-chat"),
    path(P + "chat/upload/", views_public.WidgetUploadView.as_view(), name="public-widget-upload"),
    path(P + "chat/<str:session_id>/messages/", views_public.WidgetHistoryView.as_view(), name="public-widget-history"),
]
