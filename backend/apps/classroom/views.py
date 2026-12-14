from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import IsTeacherOrAdmin
from apps.courses.access import manages_course
from apps.courses.models import Enrollment
from apps.users.models import Role

from .models import Classroom


class ClassroomSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)

    class Meta:
        model = Classroom
        fields = ["id", "course", "course_title", "title", "is_active", "created_at"]
        read_only_fields = ["created_at"]


class ClassroomViewSet(viewsets.ModelViewSet):
    serializer_class = ClassroomSerializer
    filterset_fields = ["course", "is_active"]

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsTeacherOrAdmin()]

    def get_queryset(self):
        qs = Classroom.objects.select_related("course")
        user = self.request.user
        if user.role == Role.ADMIN:
            return qs
        if user.role == Role.TEACHER:
            return qs.filter(course__teacher=user)
        if user.role == Role.STUDENT:
            return qs.filter(is_active=True, course__in=Enrollment.objects.filter(student=user).exclude(status="DROPPED").values("course"))
        return qs.none()

    def perform_create(self, serializer):
        if not manages_course(self.request.user, serializer.validated_data["course"]):
            raise PermissionDenied("You can only open classrooms for your own courses.")
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        room = self.get_object()
        if not manages_course(request.user, room.course):
            raise PermissionDenied()
        room.is_active = False
        room.save(update_fields=["is_active"])
        return Response(ClassroomSerializer(room).data)
