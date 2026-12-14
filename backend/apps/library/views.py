from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.audit.services import record
from apps.core.permissions import IsTeacherOrAdmin
from apps.users.models import Role

from .models import LibraryResource
from .serializers import LibrarySerializer


class LibraryViewSet(viewsets.ModelViewSet):
    queryset = LibraryResource.objects.select_related("subject")
    serializer_class = LibrarySerializer
    filterset_fields = ["category", "subject", "year", "author"]
    search_fields = ["title", "description", "author", "subject__name"]
    ordering_fields = ["created_at", "title", "year", "download_count"]

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsTeacherOrAdmin()]

    def perform_create(self, serializer):
        item = serializer.save(uploaded_by=self.request.user)
        record(self.request, "library_upload", f"library:{item.pk}")

    def _owner_check(self, obj):
        from rest_framework.exceptions import PermissionDenied

        if self.request.user.role == Role.TEACHER and obj.uploaded_by_id != self.request.user.id:
            raise PermissionDenied("You can only change items you uploaded.")

    def perform_update(self, serializer):
        self._owner_check(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._owner_check(instance)
        instance.file.delete(save=False)
        instance.delete()
