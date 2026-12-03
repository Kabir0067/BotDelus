from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bots.views import BotScoped, WorkspaceScoped
from apps.common.i18n import normalize_language
from apps.common.throttles import AIThrottle

from . import services

TAG = ["Analytics"]
DAYS = OpenApiParameter("days", int, required=False, description="Period length (1-365), default 30")


class OverviewSerializer(serializers.Serializer):
    period = serializers.DictField()
    totals = serializers.DictField()
    change_percent = serializers.DictField()
    series = serializers.ListField(child=serializers.DictField())
    bots = serializers.DictField()
    contacts_total = serializers.IntegerField()
    leads_new = serializers.IntegerField()
    open_handoffs = serializers.IntegerField()
    top_bots = serializers.ListField(child=serializers.DictField())


class BotReportSerializer(serializers.Serializer):
    period = serializers.DictField()
    totals = serializers.DictField()
    change_percent = serializers.DictField()
    series = serializers.ListField(child=serializers.DictField())
    rates = serializers.DictField()
    top_questions = serializers.ListField(child=serializers.DictField())
    hourly = serializers.ListField(child=serializers.DictField())
    contacts_by_channel = serializers.DictField()


class InsightsSerializer(serializers.Serializer):
    summary = serializers.CharField()
    score = serializers.IntegerField(allow_null=True)
    highlights = serializers.ListField(child=serializers.CharField())
    problems = serializers.ListField(child=serializers.CharField())
    recommendations = serializers.ListField(child=serializers.DictField())
    source = serializers.CharField()


class InsightsResponseSerializer(serializers.Serializer):
    report = BotReportSerializer()
    insights = InsightsSerializer()


class InsightsRequestSerializer(serializers.Serializer):
    days = serializers.IntegerField(min_value=1, max_value=365, default=30)


class AIUsageSerializer(serializers.Serializer):
    period = serializers.DictField()
    requests = serializers.IntegerField()
    successful = serializers.IntegerField()
    by_feature = serializers.ListField(child=serializers.DictField())


def _days(request) -> int:
    try:
        return int(request.query_params.get("days", 30))
    except ValueError:
        return 30


class OverviewView(WorkspaceScoped, APIView):
    @extend_schema(tags=TAG, summary="Dashboard: workspace totals, trends and top bots", parameters=[DAYS],
                   responses={200: OverviewSerializer})
    def get(self, request):
        return Response(services.overview(request.workspace, _days(request)))


class BotReportView(BotScoped, APIView):
    @extend_schema(tags=TAG, summary="Bot report: charts, rates, top questions, busy hours", parameters=[DAYS],
                   responses={200: BotReportSerializer})
    def get(self, request, bot_id):
        return Response(services.bot_report(self.get_bot(), _days(request)))


class BotInsightsView(BotScoped, APIView):
    throttle_classes = [AIThrottle]

    @extend_schema(tags=TAG, summary="🤖 AI report: summary, problems and recommendations",
                   request=InsightsRequestSerializer, responses={200: InsightsResponseSerializer})
    def post(self, request, bot_id):
        serializer = InsightsRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(services.ai_insights(self.get_bot(), days=serializer.validated_data["days"],
                                             language=normalize_language(self.lang), user=request.user))


class AIUsageView(WorkspaceScoped, APIView):
    @extend_schema(tags=TAG, summary="AI usage of the workspace", parameters=[DAYS], responses={200: AIUsageSerializer})
    def get(self, request):
        return Response(services.ai_usage(request.workspace, _days(request)))
