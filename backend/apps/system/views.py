import platform
import shutil
import sys
from pathlib import Path
from importlib.util import find_spec

import django
from django.conf import settings
from django.db import connection
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import serializers

from apps.audit.services import record
from apps.core.exceptions import error_response
from apps.core.permissions import IsAdmin

from . import services
from .models import BackupRecord, SystemSetting


class SettingsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response({"version": settings.APP_VERSION, "settings": services.all_settings()})

    def put(self, request):
        payload = request.data.get("settings", request.data)
        errors = {}
        for key, value in payload.items():
            if key not in services.DEFAULTS:
                errors[key] = ["Unknown setting."]
            elif type(value) is not type(services.DEFAULTS[key]) and not (isinstance(value, (int, float)) and isinstance(services.DEFAULTS[key], (int, float)) and not isinstance(value, bool)):
                errors[key] = ["Wrong type."]
        if errors:
            return error_response("Invalid settings.", 400, errors)
        for key, value in payload.items():
            SystemSetting.objects.update_or_create(key=key, defaults={"value": value, "updated_by": request.user})
        record(request, "settings_change", "system", {"keys": list(payload.keys())})
        return Response({"version": settings.APP_VERSION, "settings": services.all_settings()})


class PublicSettingsView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        data = services.all_settings()
        return Response({k: data[k] for k in services.PUBLIC_KEYS} | {"version": settings.APP_VERSION})


class HealthView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        from apps.ai_assistant.services import ollama_status

        try:
            with connection.cursor() as cur:
                cur.execute("SELECT 1")
            db_ok = True
        except Exception:  # noqa: BLE001
            db_ok = False
        total, used, free = shutil.disk_usage(settings.MEDIA_ROOT)
        media_bytes = sum(f.stat().st_size for f in Path(settings.MEDIA_ROOT).rglob("*") if f.is_file())
        layer = settings.CHANNEL_LAYERS["default"]["BACKEND"].rsplit(".", 1)[-1]
        return Response({
            "version": settings.APP_VERSION, "python": sys.version.split()[0], "django": django.get_version(), "platform": platform.platform(),
            "database": {"engine": connection.vendor, "ok": db_ok},
            "storage": {"media_bytes": media_bytes, "disk_total": total, "disk_used": used, "disk_free": free, "writable": True},
            "ai": ollama_status(),
            "transcription": {"engine_installed": find_spec("faster_whisper") is not None, "worker": "in-process background thread"},
            "websocket": {"channel_layer": layer},
            "background_worker": "in-process thread (Celery optional)",
        })


class BackupSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")

    class Meta:
        model = BackupRecord
        fields = ["id", "filename", "size_bytes", "status", "engine", "note", "created_by_name", "created_at"]


class BackupViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BackupRecord.objects.select_related("created_by")
    serializer_class = BackupSerializer
    permission_classes = [IsAdmin]

    @action(detail=False, methods=["post"])
    def create_backup(self, request):
        rec = services.create_backup(request.user, note=str(request.data.get("note", ""))[:200])
        record(request, "backup_create", f"backup:{rec.pk}", {"status": rec.status})
        return Response(BackupSerializer(rec).data, status=status.HTTP_201_CREATED if rec.status == "COMPLETED" else 500)

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        rec = self.get_object()
        if request.data.get("confirm") is not True:
            return error_response("Send {\"confirm\": true} to restore. This replaces current data.", 400)
        try:
            message = services.restore_backup(rec, request.user)
        except Exception as exc:  # noqa: BLE001
            return error_response(f"Restore failed: {exc}", 500)
        record(request, "backup_restore", f"backup:{rec.pk}")
        return Response({"success": True, "message": message})
