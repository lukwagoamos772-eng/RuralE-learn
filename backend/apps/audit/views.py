from rest_framework import viewsets

from apps.core.permissions import IsAdmin

from .models import AuditLog
from .serializers import AuditLogSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("user")
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdmin]
    filterset_fields = ["action", "user"]
    search_fields = ["username", "action", "resource"]
    ordering_fields = ["created_at", "action"]
