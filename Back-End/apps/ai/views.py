from __future__ import annotations

from django.http import StreamingHttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics, permissions, status
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bots.views import WorkspaceScoped
from apps.common.exceptions import AppError
from apps.common.i18n import L, localized, normalize_language
from apps.common.messages import t
from apps.common.serializers import DetailSerializer
from apps.common.throttles import AIThrottle

from . import assistant, byo, ideas, tools
from .models import AICredential, AssistantMessage, AssistantThread, IdeaSession
from .prompts import MODE_SUGGESTIONS
from .serializers import (
    AskSerializer, AssistantMessageSerializer, CredentialSerializer, CredentialTestResultSerializer,
    CredentialTestSerializer, ExchangeSerializer, FAQToolResultSerializer, FAQToolSerializer, FeedbackSerializer,
    IdeaBriefSerializer, IdeaBuildSerializer, IdeaSessionSerializer, InspirationSerializer, ModelListSerializer,
    PlatformStatusSerializer, ProviderPresetSerializer, SendMessageSerializer, SuggestionsSerializer,
    SystemPromptResultSerializer, SystemPromptToolSerializer, TextToolResultSerializer, TextToolSerializer,
    ThreadCreateSerializer, ThreadSerializer, ThreadUpdateSerializer,
)
from .services import platform_status

TAG = ["AI Studio"]


class EventStreamRenderer(BaseRenderer):
    media_type = "text/event-stream"
    format = "sse"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


class StatusView(APIView):
    @extend_schema(tags=TAG, summary="BotDelus AI availability", responses={200: PlatformStatusSerializer})
    def get(self, request):
        return Response(platform_status())


# --------------------------------------------------------------------------- assistant
class ThreadListCreateView(WorkspaceScoped, generics.ListAPIView):
    serializer_class = ThreadSerializer
    read_role = "viewer"
    write_role = "viewer"

    def get_queryset(self):
        qs = AssistantThread.objects.filter(user=self.request.user)
        if self.request.query_params.get("archived") not in {"1", "true"}:
            qs = qs.filter(is_archived=False)
        if self.request.query_params.get("mode"):
            qs = qs.filter(mode=self.request.query_params["mode"])
        return qs

    @extend_schema(tags=TAG, summary="Assistant conversations",
                   parameters=[OpenApiParameter("mode", str, required=False),
                               OpenApiParameter("archived", bool, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=TAG, summary="Start an assistant conversation", request=ThreadCreateSerializer,
                   responses={201: ThreadSerializer})
    def post(self, request):
        serializer = ThreadCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        thread = AssistantThread.objects.create(
            user=request.user, workspace=request.workspace, mode=data["mode"], title=data.get("title", ""),
            language=normalize_language(data.get("language") or self.lang), context=data.get("context") or {},
        )
        return Response(ThreadSerializer(thread).data, status=status.HTTP_201_CREATED)


class ThreadScoped(WorkspaceScoped):
    read_role = "viewer"
    write_role = "viewer"

    def get_thread(self) -> AssistantThread:
        thread = AssistantThread.objects.filter(user=self.request.user, pk=self.kwargs["thread_id"]).first()
        if thread is None:
            raise AppError("common.not_found", 404)
        return thread


class ThreadDetailView(ThreadScoped, APIView):
    @extend_schema(tags=TAG, summary="Conversation details", responses={200: ThreadSerializer})
    def get(self, request, thread_id):
        return Response(ThreadSerializer(self.get_thread()).data)

    @extend_schema(tags=TAG, summary="Rename / archive / change language", request=ThreadUpdateSerializer,
                   responses={200: ThreadSerializer})
    def patch(self, request, thread_id):
        thread = self.get_thread()
        serializer = ThreadUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        for key, value in serializer.validated_data.items():
            setattr(thread, key, value)
        thread.save()
        return Response(ThreadSerializer(thread).data)

    @extend_schema(tags=TAG, summary="Delete conversation", responses={200: DetailSerializer})
    def delete(self, request, thread_id):
        self.get_thread().delete()
        return Response({"detail": t("common.deleted", self.lang)})


class ThreadMessagesView(ThreadScoped, APIView):
    renderer_classes = [JSONRenderer, EventStreamRenderer]
    throttle_classes = [AIThrottle]

    @extend_schema(tags=TAG, summary="Messages of a conversation", responses={200: AssistantMessageSerializer(many=True)})
    def get(self, request, thread_id):
        messages = self.get_thread().messages.order_by("created_at")[:500]
        return Response(AssistantMessageSerializer(messages, many=True).data)

    @extend_schema(
        tags=TAG, summary="Ask the assistant (JSON or streaming SSE)", request=SendMessageSerializer,
        responses={(200, "application/json"): ExchangeSerializer, (200, "text/event-stream"): OpenApiResponse(
            response=OpenApiTypes.STR,
            description="Events: `meta`, `delta` {text}, `done` {message_id, content, suggestions}")},
        description="The answer is always in the conversation language (EN/RU). If AI is overloaded, a helpful "
                    "offline answer is returned so the user is never left without help.",
    )
    def post(self, request, thread_id):
        thread = self.get_thread()
        serializer = SendMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        content = serializer.validated_data["content"]
        if serializer.validated_data["stream"]:
            response = StreamingHttpResponse(assistant.stream_message(thread, request.user, content),
                                             content_type="text/event-stream; charset=utf-8")
            response["Cache-Control"] = "no-cache"
            response["X-Accel-Buffering"] = "no"
            return response
        user_message, answer = assistant.send_message(thread, request.user, content)
        return Response({"thread": ThreadSerializer(thread).data,
                         "user_message": AssistantMessageSerializer(user_message).data,
                         "answer": AssistantMessageSerializer(answer).data})


class AskView(WorkspaceScoped, APIView):
    throttle_classes = [AIThrottle]
    write_role = "viewer"

    @extend_schema(tags=TAG, summary="Quick ask (creates or continues a conversation)", request=AskSerializer,
                   responses={200: ExchangeSerializer})
    def post(self, request):
        serializer = AskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        thread = None
        if data.get("thread_id"):
            thread = AssistantThread.objects.filter(user=request.user, pk=data["thread_id"]).first()
        if thread is None:
            thread = AssistantThread.objects.create(user=request.user, workspace=request.workspace,
                                                    mode=data["mode"], language=normalize_language(self.lang),
                                                    context=data.get("context") or {})
        user_message, answer = assistant.send_message(thread, request.user, data["content"])
        return Response({"thread": ThreadSerializer(thread).data,
                         "user_message": AssistantMessageSerializer(user_message).data,
                         "answer": AssistantMessageSerializer(answer).data})


class MessageFeedbackView(WorkspaceScoped, APIView):
    write_role = "viewer"

    @extend_schema(tags=TAG, summary="Rate an answer (👍 1 / 👎 -1)", request=FeedbackSerializer,
                   responses={200: AssistantMessageSerializer})
    def post(self, request, message_id):
        message = AssistantMessage.objects.filter(pk=message_id, thread__user=request.user,
                                                  role=AssistantMessage.Role.ASSISTANT).first()
        if message is None:
            raise AppError("common.not_found", 404)
        serializer = FeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message.feedback = serializer.validated_data["value"]
        message.save(update_fields=["feedback", "updated_at"])
        return Response(AssistantMessageSerializer(message).data)


class SuggestionsView(APIView):
    @extend_schema(tags=TAG, summary="Starter questions for each assistant mode",
                   parameters=[OpenApiParameter("mode", str, required=False)],
                   responses={200: SuggestionsSerializer(many=True)})
    def get(self, request):
        from apps.common.i18n import get_request_language

        lang = get_request_language(request)
        modes = [request.query_params["mode"]] if request.query_params.get("mode") in MODE_SUGGESTIONS else list(MODE_SUGGESTIONS)
        return Response([{"mode": m, "suggestions": MODE_SUGGESTIONS[m][lang]} for m in modes])


# --------------------------------------------------------------------------- ideas
INDUSTRIES = [
    ("cafe", L("Café & restaurant", "Кафе и ресторан"), "☕"), ("beauty", L("Beauty salon", "Салон красоты"), "💅"),
    ("clinic", L("Clinic & dentistry", "Клиника и стоматология"), "🩺"), ("shop", L("Online store", "Интернет-магазин"), "🛍"),
    ("education", L("Education & courses", "Обучение и курсы"), "🎓"), ("realty", L("Real estate", "Недвижимость"), "🏠"),
    ("fitness", L("Fitness & sport", "Фитнес и спорт"), "🏋️"), ("travel", L("Travel agency", "Турагентство"), "✈️"),
    ("auto", L("Car service", "Автосервис"), "🚗"), ("hotel", L("Hotel", "Гостиница"), "🏨"),
    ("services", L("Legal & consulting", "Юристы и консалтинг"), "⚖️"), ("it", L("IT & digital agency", "IT и digital-агентство"), "💻"),
]
GOALS = [
    ("leads", L("Get more leads and sales", "Больше заявок и продаж"), "🎯"),
    ("support", L("24/7 customer support", "Поддержка клиентов 24/7"), "🛟"),
    ("booking", L("Online booking", "Онлайн-запись"), "📅"),
    ("feedback", L("Collect feedback and reviews", "Сбор отзывов"), "⭐"),
    ("inform", L("Inform about products and prices", "Информировать о товарах и ценах"), "📢"),
    ("hr", L("Hire staff", "Найм сотрудников"), "🤝"),
]


class InspirationView(APIView):
    @extend_schema(tags=TAG, summary="Industries and goals for the idea generator", responses={200: InspirationSerializer})
    def get(self, request):
        from apps.common.i18n import get_request_language

        lang = get_request_language(request)
        return Response({
            "industries": [{"code": c, "label": localized(label, lang), "emoji": e} for c, label, e in INDUSTRIES],
            "goals": [{"code": c, "label": localized(label, lang), "emoji": e} for c, label, e in GOALS],
        })


class IdeaListCreateView(WorkspaceScoped, generics.ListAPIView):
    serializer_class = IdeaSessionSerializer
    throttle_classes = [AIThrottle]
    write_role = "viewer"

    def get_queryset(self):
        return IdeaSession.objects.filter(user=self.request.user)

    @extend_schema(tags=TAG, summary="My idea sessions")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=TAG, summary="💡 Generate chatbot ideas for a business", request=IdeaBriefSerializer,
                   responses={201: IdeaSessionSerializer})
    def post(self, request):
        serializer = IdeaBriefSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        count = data.pop("count")
        language = normalize_language(data.pop("language", None) or self.lang)
        session = ideas.generate_ideas(user=request.user, workspace=request.workspace, brief=data,
                                       language=language, count=count)
        return Response(IdeaSessionSerializer(session).data, status=status.HTTP_201_CREATED)


class IdeaDetailView(WorkspaceScoped, APIView):
    write_role = "viewer"

    def _session(self, idea_id) -> IdeaSession:
        session = IdeaSession.objects.filter(user=self.request.user, pk=idea_id).first()
        if session is None:
            raise AppError("common.not_found", 404)
        return session

    @extend_schema(tags=TAG, summary="Idea session", responses={200: IdeaSessionSerializer})
    def get(self, request, idea_id):
        return Response(IdeaSessionSerializer(self._session(idea_id)).data)

    @extend_schema(tags=TAG, summary="Mark as favorite", request=IdeaSessionSerializer,
                   responses={200: IdeaSessionSerializer})
    def patch(self, request, idea_id):
        session = self._session(idea_id)
        session.is_favorite = bool(request.data.get("is_favorite", session.is_favorite))
        session.save(update_fields=["is_favorite", "updated_at"])
        return Response(IdeaSessionSerializer(session).data)

    @extend_schema(tags=TAG, summary="Delete idea session", responses={200: DetailSerializer})
    def delete(self, request, idea_id):
        self._session(idea_id).delete()
        return Response({"detail": t("common.deleted", self.lang)})


class IdeaBuildView(WorkspaceScoped, APIView):
    throttle_classes = [AIThrottle]

    @extend_schema(tags=TAG, summary="Turn an idea into a ready bot", request=IdeaBuildSerializer,
                   responses={201: OpenApiResponse(description="Same shape as POST /bots/magic/")})
    def post(self, request, idea_id):
        from apps.bots.serializers import BotSerializer
        from apps.bots.services import create_from_description

        session = IdeaSession.objects.filter(user=request.user, pk=idea_id).first()
        if session is None:
            raise AppError("common.not_found", 404)
        serializer = IdeaBuildSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        index = serializer.validated_data["index"]
        if index >= len(session.ideas):
            raise AppError("ai.idea_not_found", field="index")
        idea = session.ideas[index]
        bot, source = create_from_description(
            request.workspace, request.user, description=ideas.idea_to_description(idea), language=session.language,
            name=serializer.validated_data.get("name") or idea.get("title", ""), request=request,
            fallback_template=idea.get("template", ""),
        )
        return Response({"bot": BotSerializer(bot).data, "source": source}, status=status.HTTP_201_CREATED)


# --------------------------------------------------------------------------- tools
class TextToolView(WorkspaceScoped, APIView):
    throttle_classes = [AIThrottle]
    write_role = "viewer"

    @extend_schema(tags=TAG, summary="✍️ Text tools: improve, shorten, translate EN↔RU, add emoji, buttons…",
                   request=TextToolSerializer, responses={200: TextToolResultSerializer})
    def post(self, request):
        serializer = TextToolSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        target = normalize_language(data.get("target_language") or ("ru" if self.lang == "en" else "en")
                                    if data["action"] == "translate" else data.get("target_language") or self.lang)
        result = tools.text_tool(action=data["action"], text=data["text"], target_language=target,
                                 user=request.user, workspace=request.workspace)
        return Response({"result": result})


class FAQToolView(WorkspaceScoped, APIView):
    throttle_classes = [AIThrottle]
    write_role = "viewer"

    @extend_schema(tags=TAG, summary="Generate FAQ for a business", request=FAQToolSerializer,
                   responses={200: FAQToolResultSerializer})
    def post(self, request):
        serializer = FAQToolSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        faq = tools.generate_faq(business=data["business"], count=data["count"],
                                 language=normalize_language(data.get("language") or self.lang), user=request.user,
                                 workspace=request.workspace)
        return Response({"faq": faq})


class SystemPromptToolView(WorkspaceScoped, APIView):
    throttle_classes = [AIThrottle]
    write_role = "viewer"

    @extend_schema(tags=TAG, summary="Generate AI instructions (system prompt) for a bot",
                   request=SystemPromptToolSerializer, responses={200: SystemPromptResultSerializer})
    def post(self, request):
        serializer = SystemPromptToolSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        prompt = tools.generate_system_prompt(business=data["business"],
                                              language=normalize_language(data.get("language") or self.lang),
                                              user=request.user, workspace=request.workspace)
        return Response({"prompt": prompt})


# --------------------------------------------------------------------------- own AI keys
class ProviderListView(APIView):
    @extend_schema(tags=TAG, summary="AI providers you can connect with your own key",
                   responses={200: ProviderPresetSerializer(many=True)})
    def get(self, request):
        return Response([{"code": code, "name": meta["name"], "style": meta["style"], "base_url": meta["base_url"],
                          "keys_url": meta.get("keys_url", ""), "suggested_models": meta.get("suggested_models", [])}
                         for code, meta in byo.PROVIDER_PRESETS.items()])


class CredentialListCreateView(WorkspaceScoped, generics.ListAPIView):
    serializer_class = CredentialSerializer
    write_role = "admin"

    def get_queryset(self):
        return AICredential.objects.filter(workspace=self.request.workspace)

    @extend_schema(tags=TAG, summary="Own AI keys of the workspace")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=TAG, summary="Add an own AI key (encrypted)", request=CredentialSerializer,
                   responses={201: CredentialSerializer})
    def post(self, request):
        from apps.billing.services import require_feature

        require_feature(request.workspace, "custom_ai")
        serializer = CredentialSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        credential = serializer.save(workspace=request.workspace, created_by=request.user)
        return Response(CredentialSerializer(credential).data, status=status.HTTP_201_CREATED)


class CredentialScoped(WorkspaceScoped):
    write_role = "admin"

    def get_credential(self) -> AICredential:
        credential = AICredential.objects.filter(workspace=self.request.workspace, pk=self.kwargs["credential_id"]).first()
        if credential is None:
            raise AppError("common.not_found", 404)
        return credential


class CredentialDetailView(CredentialScoped, APIView):
    @extend_schema(tags=TAG, summary="Own AI key details", responses={200: CredentialSerializer})
    def get(self, request, credential_id):
        return Response(CredentialSerializer(self.get_credential()).data)

    @extend_schema(tags=TAG, summary="Update own AI key", request=CredentialSerializer,
                   responses={200: CredentialSerializer})
    def patch(self, request, credential_id):
        serializer = CredentialSerializer(self.get_credential(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(CredentialSerializer(serializer.save()).data)

    @extend_schema(tags=TAG, summary="Delete own AI key", responses={200: DetailSerializer})
    def delete(self, request, credential_id):
        self.get_credential().delete()
        return Response({"detail": t("common.deleted", self.lang)})


class CredentialTestView(CredentialScoped, APIView):
    throttle_classes = [AIThrottle]

    @extend_schema(tags=TAG, summary="Test own AI key", request=CredentialTestSerializer,
                   responses={200: CredentialTestResultSerializer})
    def post(self, request, credential_id):
        serializer = CredentialTestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(byo.test_credential(self.get_credential(), serializer.validated_data["model"]))


class CredentialModelsView(CredentialScoped, APIView):
    @extend_schema(tags=TAG, summary="List models available for this key", responses={200: ModelListSerializer})
    def get(self, request, credential_id):
        return Response({"models": byo.list_models(self.get_credential())})


__all__ = ["timezone", "permissions"]
