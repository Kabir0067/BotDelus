from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.i18n import get_request_language, localized

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    body = serializers.SerializerMethodField()
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ("id", "kind", "title", "body", "data", "is_read", "read_at", "workspace", "created_at")

    def _lang(self):
        return get_request_language(self.context.get("request"))

    def get_title(self, obj) -> str:
        return localized(obj.title, self._lang())

    def get_body(self, obj) -> str:
        return localized(obj.body, self._lang()) if obj.body else ""

    def get_is_read(self, obj) -> bool:
        return obj.read_at is not None


class UnreadCountSerializer(serializers.Serializer):
    unread = serializers.IntegerField()


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer

    def get_queryset(self):
        qs = Notification.objects.filter(user=self.request.user)
        if self.request.query_params.get("unread") in {"1", "true"}:
            qs = qs.filter(read_at__isnull=True)
        return qs

    @extend_schema(tags=["Notifications"], summary="My notifications",
                   parameters=[OpenApiParameter("unread", bool, required=False)])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class NotificationReadView(APIView):
    @extend_schema(tags=["Notifications"], summary="Mark one notification as read", request=None,
                   responses={200: UnreadCountSerializer})
    def post(self, request, pk):
        Notification.objects.filter(user=request.user, pk=pk, read_at__isnull=True).update(read_at=timezone.now())
        return Response({"unread": Notification.objects.filter(user=request.user, read_at__isnull=True).count()})


class NotificationReadAllView(APIView):
    @extend_schema(tags=["Notifications"], summary="Mark all notifications as read", request=None,
                   responses={200: UnreadCountSerializer})
    def post(self, request):
        Notification.objects.filter(user=request.user, read_at__isnull=True).update(read_at=timezone.now())
        return Response({"unread": 0})


class UnreadCountView(APIView):
    @extend_schema(tags=["Notifications"], summary="Unread notifications counter", responses={200: UnreadCountSerializer})
    def get(self, request):
        return Response({"unread": Notification.objects.filter(user=request.user, read_at__isnull=True).count()})
