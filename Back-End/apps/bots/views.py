from __future__ import annotations

import csv
import io

from django.db.models import Count, OuterRef, Subquery
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import AppError
from apps.common.i18n import get_request_language, normalize_language
from apps.common.messages import t
from apps.common.permissions import WorkspacePermission
from apps.common.serializers import DetailSerializer
from apps.common.throttles import AIThrottle

from . import knowledge, services
from .models import Bot, Contact, FAQEntry, KnowledgeSource, Lead
from .serializers import (
    AITestResponseSerializer, AITestSerializer, BotCreateSerializer, BotSerializer, BotUpdateSerializer,
    ContactSerializer, ContactUpdateSerializer, FAQBulkSerializer, FAQSerializer, FromTemplateSerializer,
    KnowledgeFileSerializer, KnowledgeSearchResultSerializer, KnowledgeSearchSerializer, KnowledgeSourceSerializer,
    KnowledgeTextSerializer, KnowledgeURLSerializer, LeadSerializer, MagicBuildResponseSerializer,
    MagicBuildSerializer, TelegramTokenSerializer, TelegramVerifyResponseSerializer,
)

BOTS, KB, RT = ["Bots"], ["Knowledge"], ["Runtime"]


class WorkspaceScoped:
    permission_classes = [permissions.IsAuthenticated, WorkspacePermission]

    @property
    def lang(self) -> str:
        return get_request_language(self.request)


class BotScoped(WorkspaceScoped):
    def get_bot(self) -> Bot:
        bot = (Bot.objects.alive().select_related("workspace", "published_version")
               .filter(workspace=self.request.workspace, pk=self.kwargs["bot_id"]).first())
        if bot is None:
            raise AppError("bots.not_found", 404)
        return bot


def annotated_bots(workspace):
    contacts = Contact.objects.filter(bot=OuterRef("pk")).values("bot").annotate(c=Count("id")).values("c")
    leads = Lead.objects.filter(bot=OuterRef("pk")).values("bot").annotate(c=Count("id")).values("c")
    return (Bot.objects.alive().filter(workspace=workspace).select_related("published_version")
            .prefetch_related("channel_connections")
            .annotate(contacts_count=Subquery(contacts), leads_count=Subquery(leads)))


# --------------------------------------------------------------------------- bots
class BotListCreateView(WorkspaceScoped, generics.ListAPIView):
    serializer_class = BotSerializer
    search_fields = ["name", "description", "telegram_username"]
    ordering_fields = ["created_at", "updated_at", "name", "last_activity_at"]

    def get_queryset(self):
        qs = annotated_bots(self.request.workspace)
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs.order_by("-created_at")

    @extend_schema(tags=BOTS, summary="List bots", parameters=[OpenApiParameter("status", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=BOTS, summary="Create a bot (blank or from a template)", request=BotCreateSerializer,
                   responses={201: BotSerializer})
    def post(self, request):
        serializer = BotCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        language = normalize_language(data.get("language") or self.lang) if data.get("language") != "auto" else "auto"
        if data.get("template"):
            bot = services.create_from_template(request.workspace, request.user, slug=data["template"],
                                                language=normalize_language(language), name=data["name"],
                                                request=request)
        else:
            bot = services.create_bot(request.workspace, request.user, name=data["name"],
                                      description=data.get("description", ""), language=language, request=request)
        return Response(BotSerializer(bot).data, status=status.HTTP_201_CREATED)


class BotMagicView(WorkspaceScoped, APIView):
    throttle_classes = [AIThrottle]

    @extend_schema(tags=BOTS, summary="✨ Magic builder: create a complete bot from a description",
                   request=MagicBuildSerializer, responses={201: MagicBuildResponseSerializer},
                   description="BotDelus AI designs the menu, texts, FAQ, lead forms and AI instructions, and "
                               "compiles a valid flow. If AI is temporarily unavailable, the closest template is used.")
    def post(self, request):
        serializer = MagicBuildSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        bot, source = services.create_from_description(
            request.workspace, request.user, description=data["description"],
            language=normalize_language(data.get("language") or self.lang), name=data.get("name", ""),
            request=request,
        )
        return Response({"bot": BotSerializer(bot).data, "source": source}, status=status.HTTP_201_CREATED)


class BotFromTemplateView(WorkspaceScoped, APIView):
    @extend_schema(tags=BOTS, summary="Create a bot from a template", request=FromTemplateSerializer,
                   responses={201: BotSerializer})
    def post(self, request):
        serializer = FromTemplateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        bot = services.create_from_template(request.workspace, request.user, slug=data["template"],
                                            language=normalize_language(data.get("language") or self.lang),
                                            name=data.get("name", ""), request=request)
        return Response(BotSerializer(bot).data, status=status.HTTP_201_CREATED)


class BotDetailView(BotScoped, APIView):
    @extend_schema(tags=BOTS, summary="Bot details", responses={200: BotSerializer})
    def get(self, request, bot_id):
        return Response(BotSerializer(annotated_bots(request.workspace).get(pk=self.get_bot().pk)).data)

    @extend_schema(tags=BOTS, summary="Update bot settings (name, language, AI, web widget…)",
                   request=BotUpdateSerializer, responses={200: BotSerializer})
    def patch(self, request, bot_id):
        bot = self.get_bot()
        serializer = BotUpdateSerializer(bot, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(BotSerializer(bot).data)

    @extend_schema(tags=BOTS, summary="Delete bot", responses={200: DetailSerializer})
    def delete(self, request, bot_id):
        services.delete_bot(self.get_bot(), request.user, request)
        return Response({"detail": t("common.deleted", self.lang)})


class BotDuplicateView(BotScoped, APIView):
    @extend_schema(tags=BOTS, summary="Duplicate bot (flow, AI settings, knowledge)", request=None,
                   responses={201: BotSerializer})
    def post(self, request, bot_id):
        copy = services.duplicate_bot(self.get_bot(), request.user, request)
        return Response(BotSerializer(copy).data, status=status.HTTP_201_CREATED)


class BotPauseView(BotScoped, APIView):
    @extend_schema(tags=BOTS, summary="Pause bot (stops answering)", request=None, responses={200: BotSerializer})
    def post(self, request, bot_id):
        bot = self.get_bot()
        bot.status = Bot.Status.PAUSED
        bot.save(update_fields=["status", "updated_at"])
        return Response(BotSerializer(bot).data)


class BotResumeView(BotScoped, APIView):
    @extend_schema(tags=BOTS, summary="Resume bot", request=None, responses={200: BotSerializer})
    def post(self, request, bot_id):
        bot = self.get_bot()
        if not bot.published_version_id:
            raise AppError("bots.not_published")
        bot.status = Bot.Status.ACTIVE
        bot.save(update_fields=["status", "updated_at"])
        if bot.telegram_connected:
            services.ensure_webhook(bot)
        return Response(BotSerializer(bot).data)


class TelegramVerifyView(WorkspaceScoped, APIView):
    @extend_schema(tags=BOTS, summary="Check a Telegram bot token", request=TelegramTokenSerializer,
                   responses={200: TelegramVerifyResponseSerializer})
    def post(self, request):
        serializer = TelegramTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        info = services.verify_telegram_token(serializer.validated_data["token"])
        return Response({"id": info["id"], "username": info.get("username", ""),
                         "first_name": info.get("first_name", ""), "link": f"https://t.me/{info.get('username', '')}"})


class TelegramProfileSerializer(serializers.Serializer):
    commands = serializers.ListField(child=serializers.DictField(), required=False, default=list,
                                     help_text='[{"command": "help", "description": "How it works"}]')
    description = serializers.CharField(max_length=512, required=False, allow_blank=True, default="")
    short_description = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")


class BotTelegramProfileView(BotScoped, APIView):
    def _payload(self, bot, synced=None):
        from .telegram_profile import suggested_commands

        return {"commands": bot.telegram_commands, "description": bot.telegram_description,
                "short_description": bot.telegram_short_description, "suggested": suggested_commands(bot),
                "connected": bot.telegram_connected, "sync": synced}

    @extend_schema(tags=BOTS, summary="Telegram command menu and bot descriptions", responses={200: OpenApiTypes.OBJECT})
    def get(self, request, bot_id):
        return Response(self._payload(self.get_bot()))

    @extend_schema(tags=BOTS, summary="Save the command menu / descriptions and push them to Telegram",
                   request=TelegramProfileSerializer, responses={200: OpenApiTypes.OBJECT})
    def put(self, request, bot_id):
        from .telegram_profile import normalize_commands, sync

        bot = self.get_bot()
        serializer = TelegramProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        bot.telegram_commands = normalize_commands(data["commands"])
        bot.telegram_description = data["description"].strip()
        bot.telegram_short_description = data["short_description"].strip()
        bot.save(update_fields=["telegram_commands", "telegram_description", "telegram_short_description", "updated_at"])
        ok, error = sync(bot) if bot.telegram_connected else (None, "")
        return Response(self._payload(bot, {"ok": ok, "error": error}))


class BotTelegramView(BotScoped, APIView):
    @extend_schema(tags=BOTS, summary="Connect Telegram (token from @BotFather)", request=TelegramTokenSerializer,
                   responses={200: BotSerializer})
    def post(self, request, bot_id):
        bot = self.get_bot()
        serializer = TelegramTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.connect_telegram(bot, serializer.validated_data["token"], request.user, request)
        bot.refresh_from_db()
        return Response(BotSerializer(bot).data)

    @extend_schema(tags=BOTS, summary="Disconnect Telegram", responses={200: BotSerializer})
    def delete(self, request, bot_id):
        bot = self.get_bot()
        services.disconnect_telegram(bot, request.user, request)
        return Response(BotSerializer(bot).data)


class BotWebhookRefreshView(BotScoped, APIView):
    @extend_schema(tags=BOTS, summary="Re-register the Telegram webhook", request=None, responses={200: BotSerializer})
    def post(self, request, bot_id):
        bot = self.get_bot()
        if not bot.telegram_connected:
            raise AppError("telegram.not_connected")
        services.ensure_webhook(bot)
        return Response(BotSerializer(bot).data)


class BotAITestView(BotScoped, APIView):
    throttle_classes = [AIThrottle]

    @extend_schema(tags=BOTS, summary="Ask the bot's AI a test question (uses knowledge & instructions)",
                   request=AITestSerializer, responses={200: AITestResponseSerializer})
    def post(self, request, bot_id):
        from apps.runtime.ai_bridge import generate_reply

        bot = self.get_bot()
        serializer = AITestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = generate_reply(bot, serializer.validated_data["message"], language=bot.resolved_language(self.lang),
                                feature="bot_test", user=request.user)
        return Response({"reply": result.text, "source": result.source, "used_knowledge": result.used_knowledge,
                         "latency_ms": result.latency_ms})


# --------------------------------------------------------------------------- knowledge
class KnowledgeListView(BotScoped, generics.ListAPIView):
    serializer_class = KnowledgeSourceSerializer

    def get_queryset(self):
        return KnowledgeSource.objects.filter(bot=self.get_bot())

    @extend_schema(tags=KB, summary="Knowledge sources of a bot")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class KnowledgeTextView(BotScoped, APIView):
    @extend_schema(tags=KB, summary="Add text knowledge", request=KnowledgeTextSerializer,
                   responses={201: KnowledgeSourceSerializer})
    def post(self, request, bot_id):
        serializer = KnowledgeTextSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        source = services.add_text_source(self.get_bot(), request.user, **serializer.validated_data)
        return Response(KnowledgeSourceSerializer(source).data, status=status.HTTP_201_CREATED)


class KnowledgeURLView(BotScoped, APIView):
    @extend_schema(tags=KB, summary="Add a web page (fetched and indexed in background)",
                   request=KnowledgeURLSerializer, responses={201: KnowledgeSourceSerializer})
    def post(self, request, bot_id):
        serializer = KnowledgeURLSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        source = services.add_url_source(self.get_bot(), request.user, **serializer.validated_data)
        source.refresh_from_db()
        return Response(KnowledgeSourceSerializer(source).data, status=status.HTTP_201_CREATED)


class KnowledgeFileView(BotScoped, APIView):
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(tags=KB, summary="Upload a file (PDF, DOCX, TXT, MD, CSV, HTML)",
                   request={"multipart/form-data": KnowledgeFileSerializer},
                   responses={201: KnowledgeSourceSerializer})
    def post(self, request, bot_id):
        serializer = KnowledgeFileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        source = services.add_file_source(self.get_bot(), request.user, uploaded=serializer.validated_data["file"],
                                          title=serializer.validated_data.get("title", ""))
        return Response(KnowledgeSourceSerializer(source).data, status=status.HTTP_201_CREATED)


class KnowledgeDetailView(BotScoped, APIView):
    def _source(self):
        source = KnowledgeSource.objects.filter(bot=self.get_bot(), pk=self.kwargs["source_id"]).first()
        if source is None:
            raise AppError("common.not_found", 404)
        return source

    @extend_schema(tags=KB, summary="Knowledge source details", responses={200: KnowledgeSourceSerializer})
    def get(self, request, bot_id, source_id):
        return Response(KnowledgeSourceSerializer(self._source()).data)

    @extend_schema(tags=KB, summary="Delete knowledge source", responses={200: DetailSerializer})
    def delete(self, request, bot_id, source_id):
        source = self._source()
        bot_pk = source.bot_id
        source.delete()
        knowledge.bump_version(bot_pk)
        return Response({"detail": t("common.deleted", self.lang)})


class KnowledgeReindexView(BotScoped, APIView):
    @extend_schema(tags=KB, summary="Re-index a source (re-fetch URL)", request=None,
                   responses={200: KnowledgeSourceSerializer})
    def post(self, request, bot_id, source_id):
        from .tasks import reindex_source

        source = KnowledgeSource.objects.filter(bot=self.get_bot(), pk=source_id).first()
        if source is None:
            raise AppError("common.not_found", 404)
        KnowledgeSource.objects.filter(pk=source.pk).update(status=KnowledgeSource.Status.PENDING)
        reindex_source.delay(str(source.pk))
        source.refresh_from_db()
        return Response(KnowledgeSourceSerializer(source).data)


class KnowledgeSearchView(BotScoped, APIView):
    @extend_schema(tags=KB, summary="Test retrieval: what the bot would find for a question",
                   request=KnowledgeSearchSerializer, responses={200: KnowledgeSearchResultSerializer})
    def post(self, request, bot_id):
        serializer = KnowledgeSearchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bot = self.get_bot()
        query = serializer.validated_data["query"]
        return Response({"faq": knowledge.match_faq(bot, query, 5), "chunks": knowledge.search_chunks(bot, query, 5)})


class FAQListCreateView(BotScoped, generics.ListAPIView):
    serializer_class = FAQSerializer
    search_fields = ["question", "answer"]

    def get_queryset(self):
        return FAQEntry.objects.filter(bot=self.get_bot())

    @extend_schema(tags=KB, summary="FAQ entries (instant answers)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(tags=KB, summary="Add FAQ entry", request=FAQSerializer, responses={201: FAQSerializer})
    def post(self, request, bot_id):
        serializer = FAQSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = services.add_faq(self.get_bot(), serializer.validated_data["question"],
                                 serializer.validated_data["answer"])
        return Response(FAQSerializer(entry).data, status=status.HTTP_201_CREATED)


class FAQBulkView(BotScoped, APIView):
    @extend_schema(tags=KB, summary="Bulk add FAQ (e.g. from the AI FAQ generator)", request=FAQBulkSerializer,
                   responses={201: FAQSerializer(many=True)})
    def post(self, request, bot_id):
        bot = self.get_bot()
        serializer = FAQBulkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data["replace"]:
            FAQEntry.objects.filter(bot=bot).delete()
        entries = []
        for item in serializer.validated_data["items"]:
            question = str(item.get("question") or item.get("q") or "").strip()
            answer = str(item.get("answer") or item.get("a") or "").strip()
            if question and answer:
                entries.append(services.add_faq(bot, question, answer, bump=False))
        knowledge.bump_version(bot.pk)
        return Response(FAQSerializer(entries, many=True).data, status=status.HTTP_201_CREATED)


class FAQDetailView(BotScoped, APIView):
    def _entry(self):
        entry = FAQEntry.objects.filter(bot=self.get_bot(), pk=self.kwargs["faq_id"]).first()
        if entry is None:
            raise AppError("common.not_found", 404)
        return entry

    @extend_schema(tags=KB, summary="Update FAQ entry", request=FAQSerializer, responses={200: FAQSerializer})
    def patch(self, request, bot_id, faq_id):
        entry = self._entry()
        serializer = FAQSerializer(entry, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        entry = serializer.save()
        entry.terms = knowledge.faq_terms(entry.question)
        entry.save(update_fields=["terms", "updated_at"])
        knowledge.bump_version(entry.bot_id)
        return Response(FAQSerializer(entry).data)

    @extend_schema(tags=KB, summary="Delete FAQ entry", responses={200: DetailSerializer})
    def delete(self, request, bot_id, faq_id):
        entry = self._entry()
        entry.delete()
        knowledge.bump_version(entry.bot_id)
        return Response({"detail": t("common.deleted", self.lang)})


# --------------------------------------------------------------------------- contacts & leads
class ContactListView(BotScoped, generics.ListAPIView):
    serializer_class = ContactSerializer
    search_fields = ["first_name", "last_name", "username", "phone", "email"]
    ordering_fields = ["last_seen_at", "first_seen_at", "messages_count"]

    def get_queryset(self):
        qs = Contact.objects.filter(bot=self.get_bot()).exclude(channel="playground")
        if self.request.query_params.get("channel"):
            qs = qs.filter(channel=self.request.query_params["channel"])
        return qs

    @extend_schema(tags=RT, summary="Bot contacts (subscribers / visitors)",
                   parameters=[OpenApiParameter("channel", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class ContactDetailView(BotScoped, APIView):
    @extend_schema(tags=RT, summary="Update contact tags / phone / e-mail", request=ContactUpdateSerializer,
                   responses={200: ContactSerializer})
    def patch(self, request, bot_id, contact_id):
        contact = Contact.objects.filter(bot=self.get_bot(), pk=contact_id).first()
        if contact is None:
            raise AppError("common.not_found", 404)
        serializer = ContactUpdateSerializer(contact, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(ContactSerializer(contact).data)


class LeadListView(BotScoped, generics.ListAPIView):
    serializer_class = LeadSerializer
    search_fields = ["title", "notes"]

    def get_queryset(self):
        qs = Lead.objects.select_related("contact").filter(bot=self.get_bot())
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    @extend_schema(tags=RT, summary="Leads collected by the bot",
                   parameters=[OpenApiParameter("status", str, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class LeadDetailView(BotScoped, APIView):
    @extend_schema(tags=RT, summary="Update lead status / notes", request=LeadSerializer, responses={200: LeadSerializer})
    def patch(self, request, bot_id, lead_id):
        lead = Lead.objects.select_related("contact").filter(bot=self.get_bot(), pk=lead_id).first()
        if lead is None:
            raise AppError("common.not_found", 404)
        serializer = LeadSerializer(lead, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(LeadSerializer(lead).data)

    @extend_schema(tags=RT, summary="Delete lead", responses={200: DetailSerializer})
    def delete(self, request, bot_id, lead_id):
        Lead.objects.filter(bot=self.get_bot(), pk=lead_id).delete()
        return Response({"detail": t("common.deleted", self.lang)})


class ExportView(BotScoped, APIView):
    @extend_schema(tags=RT, summary="Export contacts or leads as CSV",
                   parameters=[OpenApiParameter("type", str, enum=["contacts", "leads"], required=True)],
                   responses={(200, "text/csv"): str})
    def get(self, request, bot_id):
        bot = self.get_bot()
        kind = request.query_params.get("type", "leads")
        buffer = io.StringIO()
        buffer.write("﻿")
        writer = csv.writer(buffer)
        if kind == "contacts":
            writer.writerow(["id", "channel", "name", "username", "phone", "email", "language", "messages",
                             "first_seen", "last_seen", "variables"])
            for c in Contact.objects.filter(bot=bot).exclude(channel="playground").iterator():
                writer.writerow([c.pk, c.channel, c.display_name, c.username, c.phone, c.email, c.language_code,
                                 c.messages_count, c.first_seen_at.isoformat(),
                                 c.last_seen_at.isoformat() if c.last_seen_at else "", c.variables])
        else:
            leads = list(Lead.objects.select_related("contact").filter(bot=bot)[:50000])
            keys = sorted({k for lead in leads for k in (lead.data or {})})
            writer.writerow(["id", "created_at", "status", "title", "channel", "contact"] + keys + ["notes"])
            for lead in leads:
                writer.writerow([lead.pk, lead.created_at.isoformat(), lead.status, lead.title, lead.channel,
                                 lead.contact.display_name if lead.contact else ""]
                                + [lead.data.get(k, "") for k in keys] + [lead.notes])
        stamp = timezone.now().strftime("%Y%m%d-%H%M")
        response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="botdelus-{kind}-{stamp}.csv"'
        return response
