from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bots.serializers import BotSerializer
from apps.bots.views import BotScoped
from apps.common.exceptions import AppError
from apps.common.i18n import LANGUAGE_CHOICES, get_request_language, normalize_language
from apps.common.messages import t

from . import services
from .models import FlowVersion
from .nodes import node_catalog
from .templates import TEMPLATES, get_template, template_graph, template_summary
from .validator import validate_graph

TAG = ["Flows"]


class FlowSerializer(serializers.Serializer):
    graph = serializers.JSONField(help_text="React Flow graph: {nodes: [...], edges: [...], viewport?}")
    revision = serializers.IntegerField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class FlowSaveSerializer(serializers.Serializer):
    graph = serializers.JSONField()
    revision = serializers.IntegerField(required=False, help_text="Send the last known revision to avoid overwrites")


class IssueSerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()
    node_id = serializers.CharField(allow_null=True)
    field = serializers.CharField(allow_null=True)


class ValidationSerializer(serializers.Serializer):
    valid = serializers.BooleanField()
    errors = IssueSerializer(many=True)
    warnings = IssueSerializer(many=True)
    stats = serializers.DictField()


class ValidateRequestSerializer(serializers.Serializer):
    graph = serializers.JSONField(required=False, help_text="Omit to validate the saved draft")


class PublishSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class VersionSerializer(serializers.ModelSerializer):
    published_by_email = serializers.EmailField(source="published_by.email", default=None, read_only=True)
    is_current = serializers.SerializerMethodField()

    class Meta:
        model = FlowVersion
        fields = ("id", "number", "note", "checksum", "published_by_email", "is_current", "created_at")

    def get_is_current(self, obj) -> bool:
        return obj.bot.published_version_id == obj.pk


class VersionDetailSerializer(VersionSerializer):
    class Meta(VersionSerializer.Meta):
        fields = VersionSerializer.Meta.fields + ("graph",)


class PublishResponseSerializer(serializers.Serializer):
    version = VersionSerializer()
    bot = BotSerializer()
    validation = ValidationSerializer()
    webhook = serializers.DictField()


class TemplateSerializer(serializers.Serializer):
    slug = serializers.CharField()
    name = serializers.CharField()
    description = serializers.CharField()
    category = serializers.CharField()
    icon = serializers.CharField()
    popular = serializers.BooleanField()
    features = serializers.ListField(child=serializers.CharField())


class TemplateDetailSerializer(TemplateSerializer):
    graph = serializers.JSONField()


class ApplyTemplateSerializer(serializers.Serializer):
    template = serializers.SlugField()
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, required=False)


class NodeCatalogSerializer(serializers.Serializer):
    nodes = serializers.ListField(child=serializers.DictField())
    categories = serializers.ListField(child=serializers.DictField())
    variables = serializers.ListField(child=serializers.CharField())
    input_types = serializers.ListField(child=serializers.CharField())
    operators = serializers.ListField(child=serializers.CharField())


def _flow_payload(flow) -> dict:
    return {"graph": flow.graph, "revision": flow.revision, "updated_at": flow.updated_at}


class NodeCatalogView(APIView):
    @extend_schema(tags=TAG, summary="Block catalogue for the visual builder (localized)",
                   responses={200: NodeCatalogSerializer})
    def get(self, request):
        return Response(node_catalog(get_request_language(request)))


class TemplateListView(APIView):
    @extend_schema(tags=TAG, summary="Bot templates gallery", responses={200: TemplateSerializer(many=True)})
    def get(self, request):
        lang = get_request_language(request)
        return Response([template_summary(tpl, lang) for tpl in TEMPLATES])


class TemplateDetailView(APIView):
    @extend_schema(tags=TAG, summary="Template preview with its graph", responses={200: TemplateDetailSerializer})
    def get(self, request, slug):
        template = get_template(slug)
        if template is None:
            raise AppError("flows.template_not_found", 404)
        lang = get_request_language(request)
        return Response({**template_summary(template, lang), "graph": template_graph(slug, lang)})


class FlowView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Get the draft flow", responses={200: FlowSerializer})
    def get(self, request, bot_id):
        return Response(_flow_payload(services.get_flow(self.get_bot())))

    @extend_schema(tags=TAG, summary="Save the draft flow (autosave)", request=FlowSaveSerializer,
                   responses={200: FlowSerializer, 409: None})
    def put(self, request, bot_id):
        serializer = FlowSaveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        flow = services.save_draft(self.get_bot(), serializer.validated_data["graph"], request.user,
                                   revision=serializer.validated_data.get("revision"))
        return Response(_flow_payload(flow))


class FlowValidateView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Validate a graph (node-level errors & warnings)",
                   request=ValidateRequestSerializer, responses={200: ValidationSerializer})
    def post(self, request, bot_id):
        bot = self.get_bot()
        graph = request.data.get("graph") if isinstance(request.data, dict) else None
        return Response(validate_graph(graph if graph is not None else services.get_flow(bot).graph, self.lang))


class FlowApplyTemplateView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Replace the draft with a template", request=ApplyTemplateSerializer,
                   responses={200: FlowSerializer})
    def post(self, request, bot_id):
        serializer = ApplyTemplateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        language = normalize_language(serializer.validated_data.get("language") or self.lang)
        flow = services.apply_template(self.get_bot(), serializer.validated_data["template"], language, request.user)
        return Response(_flow_payload(flow))


class PublishView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="🚀 Publish the draft (creates a version and goes live)",
                   request=PublishSerializer, responses={201: PublishResponseSerializer})
    def post(self, request, bot_id):
        bot = self.get_bot()
        serializer = PublishSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        version, info = services.publish(bot, request.user, note=serializer.validated_data["note"],
                                         language=self.lang, request=request)
        bot.refresh_from_db()
        return Response({"version": VersionSerializer(version).data, "bot": BotSerializer(bot).data, **info},
                        status=status.HTTP_201_CREATED)


class VersionListView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Published versions", responses={200: VersionSerializer(many=True)})
    def get(self, request, bot_id):
        bot = self.get_bot()
        versions = FlowVersion.objects.select_related("bot", "published_by").filter(bot=bot)[:100]
        return Response(VersionSerializer(versions, many=True).data)


class VersionDetailView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Version details with graph", responses={200: VersionDetailSerializer})
    def get(self, request, bot_id, number):
        version = FlowVersion.objects.select_related("bot", "published_by").filter(bot=self.get_bot(),
                                                                                   number=number).first()
        if version is None:
            raise AppError("common.not_found", 404)
        return Response(VersionDetailSerializer(version).data)


class VersionRestoreView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Restore a version into the draft (publish afterwards)", request=None,
                   responses={200: FlowSerializer})
    def post(self, request, bot_id, number):
        flow = services.restore_version(self.get_bot(), number, request.user)
        return Response({**_flow_payload(flow), "detail": t("flows.restored", self.lang, number=number)})
