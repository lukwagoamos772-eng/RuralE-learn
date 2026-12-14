from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.core.permissions import IsAdmin
from apps.users.models import Role

from .models import SchoolClass, Subject, TimetableEntry
from .serializers import SchoolClassSerializer, SubjectSerializer, TimetableSerializer


class AdminWriteMixin:
    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsAdmin()]


class SubjectViewSet(AdminWriteMixin, viewsets.ModelViewSet):
    queryset = Subject.objects.all()
    serializer_class = SubjectSerializer
    search_fields = ["name", "code"]


class SchoolClassViewSet(AdminWriteMixin, viewsets.ModelViewSet):
    serializer_class = SchoolClassSerializer
    search_fields = ["name"]

    def get_queryset(self):
        qs = SchoolClass.objects.select_related("class_teacher").prefetch_related("students")
        user = self.request.user
        if user.role == Role.STUDENT:
            return qs.filter(students=user)
        return qs


class TimetableViewSet(AdminWriteMixin, viewsets.ModelViewSet):
    serializer_class = TimetableSerializer
    filterset_fields = ["school_class", "course", "weekday"]

    def get_queryset(self):
        qs = TimetableEntry.objects.select_related("course", "school_class", "teacher")
        user = self.request.user
        if user.role == Role.STUDENT:
            return qs.filter(school_class__students=user).distinct()
        if user.role == Role.TEACHER:
            return qs.filter(teacher=user)
        if user.role == Role.PARENT:
            return qs.filter(school_class__students__parent_links__parent=user).distinct()
        return qs
