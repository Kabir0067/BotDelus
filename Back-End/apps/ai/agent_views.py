"""REST API for BotDelus Architect (the bot-building agent)."""
from __future__ import annotations

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bots.models import Bot
from apps.bots.views import WorkspaceScoped
from apps.common.exceptions import AppError
from apps.common.i18n import LANGUAGE_CHOICES, normalize_language
from apps.common.messages import t
from apps.common.serializers import DetailSerializer
from apps.common.throttles import AIThrottle

from . import agent
from .models import AgentSession

TAG = ["AI agent"]


class AgentSessionListSerializer(serializers.ModelSerializer):
    bot_name = serializers.CharField(source="bot.name", default=None, read_only=True)
    bot_id = serializers.UUIDField(source="bot.pk", default=None, read_only=True)

    class Meta:
        model = AgentSession
        fields = ("id", "title", "language", "bot_id", "bot_name", "created_at", "updated_at")


class AgentSessionCreateSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False,
                                       help_text="Language of the bot to build (defaults to the interface language)")
    bot_id = serializers.UUIDField(required=False, allow_null=True, help_text="Improve an existing bot")


class AgentSecretSerializer(serializers.Serializer):
    field = serializers.ChoiceField(choices=agent.SECRET_FIELDS)
    value = serializers.CharField(max_length=300, trim_whitespace=True)


class AgentMessageSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    secret = AgentSecretSerializer(required=False,
                                   help_text="Bot tokens go here: they are stored encrypted and never shown to AI")

    def validate(self, attrs):
        if not attrs.get("content", "").strip() and not attrs.get("secret"):
            raise AppError("agent.empty_message", field="content")
        return attrs


class AgentScoped(WorkspaceScoped):
    write_role = "editor"

    def get_session(self) -> AgentSession:
        session = (AgentSession.objects.select_related("bot", "workspace")
                   .filter(pk=self.kwargs["session_id"], user=self.request.user, workspace=self.request.workspace,
                           is_archived=False).first())
        if session is None:
            raise AppError("agent.not_found", 404)
        return session


class AgentSessionListView(AgentScoped, generics.ListAPIView):
    serializer_class = AgentSessionListSerializer

    def get_queryset(self):
        return (AgentSession.objects.select_related("bot")
                .filter(user=self.request.user, workspace=self.request.workspace, is_archived=False))

    @extend_schema(tags=TAG, summary="My conversations with the bot-building agent")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=TAG, summary="🤖 Start BotDelus Architect — the agent that builds the whole bot for you",
                   request=AgentSessionCreateSerializer, responses={201: OpenApiTypes.OBJECT},
                   description="Describe your business in the chat: the agent designs the scenario, writes texts and "
                               "FAQ, asks for the Telegram token (sent via `secret`, never shown to AI), connects it "
                               "and publishes the bot.")
    def post(self, request):
        serializer = AgentSessionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        bot = None
        if data.get("bot_id"):
            bot = Bot.objects.alive().filter(workspace=request.workspace, pk=data["bot_id"]).first()
            if bot is None:
                raise AppError("bots.not_found", 404)
        ui_lang = normalize_language(self.lang)
        session = agent.start_session(user=request.user, workspace=request.workspace,
                                      language=data.get("language") or ui_lang, ui_lang=ui_lang, bot=bot)
        return Response(agent.session_payload(session), status=status.HTTP_201_CREATED)


class AgentSessionDetailView(AgentScoped, APIView):
    @extend_schema(tags=TAG, summary="Agent conversation with bot status and launch progress",
                   responses={200: OpenApiTypes.OBJECT})
    def get(self, request, session_id):
        return Response(agent.session_payload(self.get_session()))

    @extend_schema(tags=TAG, summary="Delete an agent conversation (the bot stays)", responses={200: DetailSerializer})
    def delete(self, request, session_id):
        session = self.get_session()
        session.is_archived = True
        session.save(update_fields=["is_archived", "updated_at"])
        return Response({"detail": t("common.deleted", self.lang)})


class AgentMessageView(AgentScoped, APIView):
    throttle_classes = [AIThrottle]

    @extend_schema(tags=TAG, summary="Send a message (or a token) to the agent — it plans and executes the next steps",
                   request=AgentMessageSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, session_id):
        serializer = AgentMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        session = agent.handle_turn(self.get_session(), request.user, content=data.get("content", ""),
                                    secret=data.get("secret"), ui_lang=normalize_language(self.lang), request=request)
        return Response(agent.session_payload(session))
