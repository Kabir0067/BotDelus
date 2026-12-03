from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.services import require_feature
from apps.bots.models import Contact
from apps.bots.serializers import ContactSerializer
from apps.bots.telegram import TelegramClient, TelegramError
from apps.bots.views import BotScoped
from apps.common.choices import PUSH_CHANNELS
from apps.common.exceptions import AppError
from apps.common.i18n import LANGUAGE_CHOICES
from apps.common.messages import t
from apps.common.serializers import DetailSerializer
from apps.common.throttles import AIThrottle

from .channels import playground_message
from .delivery import DeliveryError, send_proactive
from .engine import Outgoing
from .models import (
    Attachment, BotEvent, Broadcast, Conversation, Message, Order, Sequence, SequenceStep, SequenceSubscription,
)
from .segments import audience

TAG = ["Runtime"]


# --------------------------------------------------------------------------- serializers
class PlaygroundRequestSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    button = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    reset = serializers.BooleanField(default=False, help_text="Start the conversation from scratch")
    source = serializers.ChoiceField(choices=["draft", "published"], default="draft")
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)
    attachment_type = serializers.ChoiceField(choices=["", "photo", "document", "voice", "location", "contact"],
                                              required=False, default="",
                                              help_text="Simulate a media message (voice uses `text` as transcript)")


class PlaygroundResponseSerializer(serializers.Serializer):
    conversation_id = serializers.UUIDField()
    messages = serializers.ListField(child=serializers.DictField())
    state = serializers.DictField()
    trace = serializers.ListField(child=serializers.DictField())


class MessageSerializer(serializers.ModelSerializer):
    operator_email = serializers.EmailField(source="operator.email", default=None, read_only=True)

    class Meta:
        model = Message
        fields = ("id", "direction", "sender", "kind", "text", "payload", "node_id", "ai_generated",
                  "operator_email", "created_at")


class ConversationSerializer(serializers.ModelSerializer):
    contact = ContactSerializer(read_only=True)
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ("id", "channel", "chat_id", "status", "needs_human", "contact", "message_count", "last_message",
                  "last_message_at", "created_at", "ended_at")

    def get_last_message(self, obj) -> dict | None:
        cache = self.context.get("last_messages")
        message = cache.get(obj.pk) if cache is not None else obj.messages.order_by("-created_at", "-id").first()
        if message is None:
            return None
        return {"text": message.text[:200], "direction": message.direction, "sender": message.sender,
                "created_at": message.created_at}


class ConversationDetailSerializer(ConversationSerializer):
    messages = serializers.SerializerMethodField()

    class Meta(ConversationSerializer.Meta):
        fields = ConversationSerializer.Meta.fields + ("messages", "state", "current_node_id")

    def get_messages(self, obj) -> list[dict]:
        rows = list(obj.messages.select_related("operator").order_by("-created_at", "-id")[:300])[::-1]
        return MessageSerializer(rows, many=True).data


class ReplySerializer(serializers.Serializer):
    text = serializers.CharField(max_length=4000)


class SegmentSerializer(serializers.Serializer):
    tags_any = serializers.ListField(child=serializers.CharField(max_length=40), required=False)
    tags_all = serializers.ListField(child=serializers.CharField(max_length=40), required=False)
    exclude_tags = serializers.ListField(child=serializers.CharField(max_length=40), required=False)
    language = serializers.ChoiceField(choices=["", "en", "ru"], required=False)
    active_within_days = serializers.IntegerField(min_value=1, max_value=3650, required=False)
    has_lead = serializers.BooleanField(required=False, allow_null=True, default=None)
    has_paid = serializers.BooleanField(required=False, allow_null=True, default=None)
    variables = serializers.DictField(child=serializers.CharField(max_length=200), required=False)


class BroadcastSerializer(serializers.ModelSerializer):
    channels = serializers.ListField(child=serializers.ChoiceField(choices=PUSH_CHANNELS), required=False)
    segment = SegmentSerializer(required=False)

    class Meta:
        model = Broadcast
        fields = ("id", "text", "image_url", "link_buttons", "channels", "segment", "scheduled_at", "status", "total",
                  "sent", "failed", "error", "started_at", "finished_at", "created_at")
        read_only_fields = ("id", "status", "total", "sent", "failed", "error", "started_at", "finished_at",
                            "created_at")

    def validate_link_buttons(self, value):
        if not isinstance(value, list) or len(value) > 5:
            raise serializers.ValidationError("Up to 5 link buttons.")
        for item in value:
            if not isinstance(item, dict) or not item.get("label") or not str(item.get("url", "")).startswith("http"):
                raise serializers.ValidationError('Each button needs "label" and an http(s) "url".')
        return value

    def validate_scheduled_at(self, value):
        if value and value <= timezone.now():
            raise AppError("broadcasts.schedule_past", field="scheduled_at")
        return value


class AudiencePreviewSerializer(serializers.Serializer):
    channels = serializers.ListField(child=serializers.ChoiceField(choices=PUSH_CHANNELS), required=False)
    segment = SegmentSerializer(required=False)


class AudienceCountSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    by_channel = serializers.DictField()


class BotEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = BotEvent
        fields = ("id", "level", "code", "message", "data", "created_at")


class OrderSerializer(serializers.ModelSerializer):
    contact = ContactSerializer(read_only=True)

    class Meta:
        model = Order
        fields = ("id", "title", "description", "amount", "currency", "status", "provider", "channel", "contact",
                  "telegram_charge_id", "provider_charge_id", "data", "paid_at", "created_at")


class SequenceStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = SequenceStep
        fields = ("id", "position", "delay_minutes", "text", "image_url", "link_buttons")
        read_only_fields = ("id", "position")


class SequenceSerializer(serializers.ModelSerializer):
    steps = SequenceStepSerializer(many=True)
    subscribers = serializers.SerializerMethodField()

    class Meta:
        model = Sequence
        fields = ("id", "name", "description", "trigger", "is_active", "steps", "subscribers", "created_at")
        read_only_fields = ("id", "subscribers", "created_at")

    def get_subscribers(self, obj) -> dict:
        rows = obj.subscriptions.values("status").annotate(n=Count("id"))
        return {r["status"]: r["n"] for r in rows}

    def validate_steps(self, value):
        if len(value) > 30:
            raise serializers.ValidationError("Up to 30 steps.")
        return value

    def save_steps(self, sequence, steps):
        SequenceStep.objects.filter(sequence=sequence).delete()
        SequenceStep.objects.bulk_create([SequenceStep(sequence=sequence, position=i, **step)
                                          for i, step in enumerate(steps)])

    def create(self, validated_data):
        steps = validated_data.pop("steps", [])
        sequence = Sequence.objects.create(**validated_data)
        self.save_steps(sequence, steps)
        return sequence

    def update(self, instance, validated_data):
        steps = validated_data.pop("steps", None)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        instance.save()
        if steps is not None:
            self.save_steps(instance, steps)
        return instance


class SequenceSubscriptionSerializer(serializers.ModelSerializer):
    contact = ContactSerializer(read_only=True)

    class Meta:
        model = SequenceSubscription
        fields = ("id", "contact", "status", "next_step", "next_run_at", "last_sent_at", "created_at")


class ContactIdsSerializer(serializers.Serializer):
    contact_ids = serializers.ListField(child=serializers.UUIDField(), min_length=1, max_length=1000)


class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = ("id", "kind", "channel", "file_name", "mime_type", "size", "data", "created_at")


# --------------------------------------------------------------------------- playground & inbox
class PlaygroundView(BotScoped, APIView):
    throttle_classes = [AIThrottle]

    @extend_schema(tags=TAG, summary="🧪 Playground: chat with the draft bot in the browser",
                   request=PlaygroundRequestSerializer, responses={200: PlaygroundResponseSerializer},
                   description="First call (or `reset: true`) starts the flow. Send `text`, a `button` id from previous "
                               "messages, or simulate media with `attachment_type`. Returns state and execution trace.")
    def post(self, request, bot_id):
        serializer = PlaygroundRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response(playground_message(self.get_bot(), request.user, text=data["text"], button=data["button"],
                                           reset=data["reset"], source=data["source"], language=data.get("language"),
                                           attachment_type=data["attachment_type"]))


class ConversationListView(BotScoped, generics.ListAPIView):
    serializer_class = ConversationSerializer

    def get_queryset(self):
        qs = Conversation.objects.select_related("contact").filter(bot=self.get_bot(), is_test=False)
        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("needs_human") in {"1", "true"}:
            qs = qs.filter(needs_human=True)
        if params.get("channel"):
            qs = qs.filter(channel=params["channel"])
        if params.get("search"):
            term = params["search"]
            qs = qs.filter(Q(contact__first_name__icontains=term) | Q(contact__last_name__icontains=term)
                           | Q(contact__username__icontains=term) | Q(contact__phone__icontains=term))
        return qs.order_by("-needs_human", "-last_message_at")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        page = getattr(self, "_page_ids", None)
        if page:
            last = {}
            for message in Message.objects.filter(conversation_id__in=page).order_by("conversation_id", "-created_at",
                                                                                      "-id"):
                last.setdefault(message.conversation_id, message)
            context["last_messages"] = last
        return context

    def paginate_queryset(self, queryset):
        page = super().paginate_queryset(queryset)
        if page is not None:
            self._page_ids = [c.pk for c in page]
        return page

    @extend_schema(tags=TAG, summary="Inbox: conversations",
                   parameters=[OpenApiParameter("status", str, required=False),
                               OpenApiParameter("needs_human", bool, required=False),
                               OpenApiParameter("channel", str, required=False),
                               OpenApiParameter("search", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class ConversationScoped(BotScoped):
    def get_conversation(self) -> Conversation:
        conversation = (Conversation.objects.select_related("contact", "bot")
                        .filter(bot=self.get_bot(), pk=self.kwargs["conversation_id"], is_test=False).first())
        if conversation is None:
            raise AppError("common.not_found", 404)
        return conversation


class ConversationDetailView(ConversationScoped, APIView):
    @extend_schema(tags=TAG, summary="Conversation with messages", responses={200: ConversationDetailSerializer})
    def get(self, request, bot_id, conversation_id):
        return Response(ConversationDetailSerializer(self.get_conversation()).data)


class ConversationReplyView(ConversationScoped, APIView):
    @extend_schema(tags=TAG, summary="Reply as an operator (Telegram, WhatsApp, Instagram, website)",
                   request=ReplySerializer, responses={201: MessageSerializer})
    def post(self, request, bot_id, conversation_id):
        conversation = self.get_conversation()
        serializer = ReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            send_proactive(conversation.bot, conversation.contact, [Outgoing(text=serializer.validated_data["text"])],
                           sender=Message.Sender.OPERATOR, operator=request.user, conversation=conversation)
        except DeliveryError as exc:
            raise AppError("telegram.send_failed", 502, detail=str(exc)) from exc
        Conversation.objects.filter(pk=conversation.pk).update(needs_human=True, status=Conversation.Status.HANDOFF,
                                                               assigned_to=request.user)
        message = conversation.messages.order_by("-id").first()
        return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)


class ConversationResolveView(ConversationScoped, APIView):
    @extend_schema(tags=TAG, summary="Resolve: hand the chat back to the bot", request=None,
                   responses={200: ConversationSerializer})
    def post(self, request, bot_id, conversation_id):
        conversation = self.get_conversation()
        conversation.needs_human = False
        conversation.status = Conversation.Status.ENDED
        conversation.ended_at = timezone.now()
        conversation.current_node_id = ""
        conversation.waiting = False
        conversation.save()
        return Response(ConversationSerializer(conversation).data)


class ConversationTakeoverView(ConversationScoped, APIView):
    @extend_schema(tags=TAG, summary="Take over: pause the bot in this chat", request=None,
                   responses={200: ConversationSerializer})
    def post(self, request, bot_id, conversation_id):
        conversation = self.get_conversation()
        conversation.needs_human = True
        conversation.status = Conversation.Status.HANDOFF
        conversation.assigned_to = request.user
        conversation.save()
        return Response(ConversationSerializer(conversation).data)


# --------------------------------------------------------------------------- broadcasts
class BroadcastListCreateView(BotScoped, generics.ListAPIView):
    serializer_class = BroadcastSerializer

    def get_queryset(self):
        return Broadcast.objects.filter(bot=self.get_bot())

    @extend_schema(tags=TAG, summary="Broadcasts")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=TAG, summary="📣 Broadcast now or later, to a segment (tags, language, activity…)",
                   request=BroadcastSerializer, responses={201: BroadcastSerializer},
                   description="WhatsApp/Instagram contacts receive it only within 24 h of their last message "
                               "(Meta policy).")
    def post(self, request, bot_id):
        bot = self.get_bot()
        require_feature(bot.workspace, "broadcasts")
        serializer = BroadcastSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        channels = serializer.validated_data.get("channels") or ["telegram"]
        if "telegram" in channels and not bot.telegram_connected and len(channels) == 1:
            raise AppError("telegram.not_connected")
        scheduled = serializer.validated_data.get("scheduled_at")
        broadcast = serializer.save(bot=bot, created_by=request.user, channels=channels,
                                    status=Broadcast.Status.SCHEDULED if scheduled else Broadcast.Status.QUEUED)
        if not scheduled:
            from .tasks import send_broadcast

            transaction.on_commit(lambda: send_broadcast.delay(str(broadcast.pk)))
        return Response(BroadcastSerializer(broadcast).data, status=status.HTTP_201_CREATED)


class AudiencePreviewView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="How many contacts a segment reaches", request=AudiencePreviewSerializer,
                   responses={200: AudienceCountSerializer})
    def post(self, request, bot_id):
        serializer = AudiencePreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        by_channel: dict[str, int] = {}
        for contact in audience(self.get_bot(), serializer.validated_data.get("channels") or ["telegram"],
                                serializer.validated_data.get("segment") or {}):
            by_channel[contact.channel] = by_channel.get(contact.channel, 0) + 1
        return Response({"count": sum(by_channel.values()), "by_channel": by_channel})


class BroadcastCancelView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Cancel a scheduled or running broadcast", request=None,
                   responses={200: BroadcastSerializer})
    def post(self, request, bot_id, broadcast_id):
        broadcast = Broadcast.objects.filter(bot=self.get_bot(), pk=broadcast_id).first()
        if broadcast is None:
            raise AppError("common.not_found", 404)
        if broadcast.status in (Broadcast.Status.SCHEDULED, Broadcast.Status.QUEUED, Broadcast.Status.SENDING):
            broadcast.status = Broadcast.Status.CANCELED
            broadcast.finished_at = timezone.now()
            broadcast.save(update_fields=["status", "finished_at", "updated_at"])
        return Response(BroadcastSerializer(broadcast).data)


# --------------------------------------------------------------------------- orders
class OrderListView(BotScoped, generics.ListAPIView):
    serializer_class = OrderSerializer
    search_fields = ["title"]

    def get_queryset(self):
        qs = Order.objects.select_related("contact").filter(bot=self.get_bot())
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    @extend_schema(tags=TAG, summary="💰 Orders paid inside the bot",
                   parameters=[OpenApiParameter("status", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class OrderDetailView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Order details", responses={200: OrderSerializer})
    def get(self, request, bot_id, order_id):
        order = Order.objects.select_related("contact").filter(bot=self.get_bot(), pk=order_id).first()
        if order is None:
            raise AppError("common.not_found", 404)
        return Response(OrderSerializer(order).data)


class OrderRefundView(BotScoped, APIView):
    write_role = "admin"

    @extend_schema(tags=TAG, summary="Refund a Telegram Stars payment", request=None, responses={200: OrderSerializer})
    def post(self, request, bot_id, order_id):
        bot = self.get_bot()
        order = Order.objects.select_related("contact").filter(bot=bot, pk=order_id).first()
        if order is None:
            raise AppError("common.not_found", 404)
        if order.status != Order.Status.PAID:
            raise AppError("orders.not_paid")
        if order.currency != "XTR" or not bot.telegram_connected:
            raise AppError("orders.refund_unsupported")
        try:
            TelegramClient(bot.get_telegram_token()).call("refundStarPayment", {
                "user_id": int(order.contact.external_id), "telegram_payment_charge_id": order.telegram_charge_id})
        except TelegramError as exc:
            raise AppError("orders.refund_failed", 502, detail=exc.description) from exc
        order.status = Order.Status.REFUNDED
        order.save(update_fields=["status", "updated_at"])
        return Response(OrderSerializer(order).data)


# --------------------------------------------------------------------------- sequences (auto-funnels)
class SequenceListView(BotScoped, generics.ListAPIView):
    serializer_class = SequenceSerializer

    def get_queryset(self):
        return Sequence.objects.filter(bot=self.get_bot()).prefetch_related("steps")

    @extend_schema(tags=TAG, summary="Auto-funnels (drip sequences)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=TAG, summary="Create an auto-funnel with steps", request=SequenceSerializer,
                   responses={201: SequenceSerializer})
    def post(self, request, bot_id):
        bot = self.get_bot()
        require_feature(bot.workspace, "sequences")
        serializer = SequenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sequence = serializer.save(bot=bot)
        return Response(SequenceSerializer(sequence).data, status=status.HTTP_201_CREATED)


class SequenceScoped(BotScoped):
    def get_sequence(self) -> Sequence:
        sequence = Sequence.objects.filter(bot=self.get_bot(), pk=self.kwargs["sequence_id"]).first()
        if sequence is None:
            raise AppError("sequences.not_found", 404)
        return sequence


class SequenceDetailView(SequenceScoped, APIView):
    @extend_schema(tags=TAG, summary="Auto-funnel details", responses={200: SequenceSerializer})
    def get(self, request, bot_id, sequence_id):
        return Response(SequenceSerializer(self.get_sequence()).data)

    @extend_schema(tags=TAG, summary="Update auto-funnel (steps are replaced when sent)", request=SequenceSerializer,
                   responses={200: SequenceSerializer})
    def patch(self, request, bot_id, sequence_id):
        serializer = SequenceSerializer(self.get_sequence(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(SequenceSerializer(serializer.save()).data)

    @extend_schema(tags=TAG, summary="Delete auto-funnel", responses={200: DetailSerializer})
    def delete(self, request, bot_id, sequence_id):
        self.get_sequence().delete()
        return Response({"detail": t("common.deleted", self.lang)})


class SequenceSubscribersView(SequenceScoped, generics.ListAPIView):
    serializer_class = SequenceSubscriptionSerializer

    def get_queryset(self):
        return SequenceSubscription.objects.select_related("contact").filter(sequence=self.get_sequence())

    @extend_schema(tags=TAG, summary="Auto-funnel subscribers")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=TAG, summary="Subscribe contacts manually", request=ContactIdsSerializer,
                   responses={200: AudienceCountSerializer})
    def post(self, request, bot_id, sequence_id):
        from .sequences import subscribe

        sequence = self.get_sequence()
        serializer = ContactIdsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        count = 0
        for contact in Contact.objects.filter(bot=sequence.bot, pk__in=serializer.validated_data["contact_ids"]):
            count += bool(subscribe(sequence.bot, sequence, contact))
        return Response({"count": count, "by_channel": {}})


# --------------------------------------------------------------------------- attachments & logs
class AttachmentListView(BotScoped, generics.ListAPIView):
    serializer_class = AttachmentSerializer

    def get_queryset(self):
        qs = Attachment.objects.filter(bot=self.get_bot())
        if self.request.query_params.get("contact"):
            qs = qs.filter(contact_id=self.request.query_params["contact"])
        return qs

    @extend_schema(tags=TAG, summary="Files, photos and voice messages received from users",
                   parameters=[OpenApiParameter("contact", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class AttachmentDownloadView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Download a received file (proxied, tokens stay secret)",
                   responses={(200, "application/octet-stream"): bytes})
    def get(self, request, bot_id, attachment_id):
        bot = self.get_bot()
        item = Attachment.objects.filter(bot=bot, pk=attachment_id).first()
        if item is None or item.kind in ("location", "contact"):
            raise AppError("common.not_found", 404)
        if item.file:
            return FileResponse(item.file.open("rb"), filename=item.file_name or "file")
        content, mime = b"", item.mime_type or "application/octet-stream"
        try:
            if item.channel == "telegram" and bot.telegram_connected:
                content, _ = TelegramClient(bot.get_telegram_token()).download_file(item.external_id)
            elif item.channel in ("whatsapp", "instagram"):
                from apps.channels.services import connection_for

                content, mime = _download_meta(connection_for(bot, item.channel), item, mime)
        except (TelegramError, Exception) as exc:  # noqa: BLE001
            raise AppError("common.not_found", 404) from exc
        if not content:
            raise AppError("common.not_found", 404)
        response = HttpResponse(content, content_type=mime)
        response["Content-Disposition"] = f'attachment; filename="{item.file_name or item.kind}"'
        return response


def _download_meta(connection, item, mime):
    from apps.ai.clients import get_http_client
    from apps.channels import meta

    if connection is None:
        return b"", mime
    token = connection.get_access_token()
    url = item.external_id
    if item.channel == "whatsapp":
        info = meta.request("whatsapp", "GET", item.external_id, token)
        url, mime = info.get("url", ""), info.get("mime_type", mime)
    response = get_http_client().get(url, headers={"Authorization": f"Bearer {token}"}, timeout=60)
    return (response.content if response.status_code == 200 else b""), mime


class BotEventListView(BotScoped, generics.ListAPIView):
    serializer_class = BotEventSerializer

    def get_queryset(self):
        qs = BotEvent.objects.filter(bot=self.get_bot())
        if self.request.query_params.get("level"):
            qs = qs.filter(level=self.request.query_params["level"])
        return qs

    @extend_schema(tags=TAG, summary="Bot runtime logs (errors, warnings)",
                   parameters=[OpenApiParameter("level", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


__all__ = ["timedelta"]
