from django.db import transaction
from django.db.models import Count, Prefetch, Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.audit.services import record
from apps.core.permissions import IsStudent, IsTeacherOrAdmin
from apps.users.models import Role, User

from . import services
from .access import can_access_content, manages_course
from .models import Chapter, Course, Enrollment, Lesson, LessonProgress, LessonResource, Module
from .serializers import (ChapterSerializer, CourseSerializer, EnrollmentSerializer, LessonSerializer, ModuleSerializer, ResourceSerializer,
                          ResourceUploadSerializer)

WRITE_ACTIONS = {"update", "partial_update", "destroy", "publish", "unpublish", "archive", "enroll_students"}


class CourseViewSet(viewsets.ModelViewSet):
    serializer_class = CourseSerializer
    filterset_fields = ["status", "subject", "teacher"]
    search_fields = ["title", "description", "subject__name", "teacher__first_name", "teacher__last_name"]
    ordering_fields = ["title", "created_at"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action in ("enroll", "drop"):
            return [IsStudent()]
        if self.action in ("content", "dashboard_students"):
            return [IsAuthenticated()]
        return [IsTeacherOrAdmin()]

    def get_queryset(self):
        qs = Course.objects.select_related("teacher", "subject").prefetch_related("prerequisites").annotate(
            lesson_count=Count("modules__lessons", filter=Q(modules__lessons__is_published=True), distinct=True),
            enrolled_count=Count("enrollments", filter=~Q(enrollments__status="DROPPED"), distinct=True))
        user = self.request.user
        if not user.is_authenticated:
            qs = qs.filter(status=Course.Status.PUBLISHED)
        elif user.role == Role.TEACHER:
            qs = qs.filter(Q(teacher=user) | Q(status=Course.Status.PUBLISHED))
            if self.request.query_params.get("mine"):
                qs = qs.filter(teacher=user)
        elif user.role != Role.ADMIN:
            own = Enrollment.objects.filter(student=user).exclude(status="DROPPED").values("course_id")
            qs = qs.filter(Q(status=Course.Status.PUBLISHED) | Q(pk__in=own))
            if self.request.query_params.get("mine"):
                qs = qs.filter(pk__in=own)
        return qs

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        user = self.request.user
        if user.is_authenticated and user.role == Role.STUDENT:
            ctx["enrollments"] = {e.course_id: e for e in Enrollment.objects.filter(student=user)}
        return ctx

    def get_object(self):
        obj = super().get_object()
        if self.action in WRITE_ACTIONS and not manages_course(self.request.user, obj):
            raise PermissionDenied("You can only modify your own courses.")
        return obj

    def perform_create(self, serializer):
        user = self.request.user
        course = serializer.save(teacher=user) if user.role == Role.TEACHER else serializer.save()
        record(self.request, "course_create", f"course:{course.pk}")

    def perform_update(self, serializer):
        if self.request.user.role == Role.TEACHER:
            serializer.save(teacher=serializer.instance.teacher)
        else:
            serializer.save()
        record(self.request, "course_update", f"course:{serializer.instance.pk}")

    def perform_destroy(self, instance):
        record(self.request, "course_delete", f"course:{instance.pk}")
        instance.delete()

    def _set_status(self, request, new_status):
        course = self.get_object()
        course.status = new_status
        course.save(update_fields=["status", "updated_at"])
        record(request, f"course_{new_status.lower()}", f"course:{course.pk}")
        return Response(self.get_serializer(course).data)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        return self._set_status(request, Course.Status.PUBLISHED)

    @action(detail=True, methods=["post"])
    def unpublish(self, request, pk=None):
        return self._set_status(request, Course.Status.DRAFT)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        return self._set_status(request, Course.Status.ARCHIVED)

    @action(detail=True, methods=["get"])
    def content(self, request, pk=None):
        course = self.get_object()
        if not can_access_content(request.user, course):
            raise PermissionDenied("You are not enrolled in this course.")
        manage = manages_course(request.user, course)
        lessons = Lesson.objects.all() if manage else Lesson.objects.filter(is_published=True)
        modules = course.modules.prefetch_related(Prefetch("lessons", queryset=lessons.order_by("order", "id"), to_attr="visible_lessons"))
        progress = {p.lesson_id: p for p in LessonProgress.objects.filter(student=request.user, lesson__module__course=course)} if request.user.role == Role.STUDENT else {}
        enrollment = Enrollment.objects.filter(student=request.user, course=course).first() if request.user.role == Role.STUDENT else None
        ctx = self.get_serializer_context()
        return Response({
            "course": CourseSerializer(self.get_queryset().get(pk=course.pk), context=ctx).data,
            "enrollment": EnrollmentSerializer(enrollment).data if enrollment else None,
            "modules": [{
                "id": m.id, "title": m.title, "description": m.description, "order": m.order,
                "lessons": [{"id": l.id, "title": l.title, "kind": l.kind, "order": l.order, "duration_minutes": l.duration_minutes,
                             "is_required": l.is_required, "is_published": l.is_published,
                             "completed": bool(progress.get(l.id) and progress[l.id].completed),
                             "watch_percentage": progress[l.id].watch_percentage if l.id in progress else 0} for l in m.visible_lessons],
            } for m in modules],
        })

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def enroll(self, request, pk=None):
        course = self.get_object()
        if course.status != Course.Status.PUBLISHED:
            raise ValidationError("This course is not open for enrollment.")
        done = set(Enrollment.objects.filter(student=request.user, status=Enrollment.Status.COMPLETED).values_list("course_id", flat=True))
        missing = [c.title for c in course.prerequisites.all() if c.pk not in done]
        if missing:
            raise ValidationError(f"Complete these prerequisites first: {', '.join(missing)}.")
        enrollment, created = Enrollment.objects.get_or_create(student=request.user, course=course)
        if not created:
            if enrollment.status != Enrollment.Status.DROPPED:
                raise ValidationError("You are already enrolled in this course.")
            enrollment.status = Enrollment.Status.ACTIVE
            enrollment.save(update_fields=["status"])
        record(request, "enroll", f"course:{course.pk}")
        return Response(EnrollmentSerializer(enrollment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def drop(self, request, pk=None):
        enrollment = Enrollment.objects.filter(student=request.user, course_id=pk).first()
        if not enrollment:
            raise ValidationError("You are not enrolled in this course.")
        enrollment.status = Enrollment.Status.DROPPED
        enrollment.save(update_fields=["status"])
        return Response(EnrollmentSerializer(enrollment).data)

    @action(detail=True, methods=["post"], url_path="enroll-students")
    @transaction.atomic
    def enroll_students(self, request, pk=None):
        from apps.academics.models import SchoolClass

        course = self.get_object()
        ids = set(request.data.get("student_ids", []) or [])
        if request.data.get("class_id"):
            klass = SchoolClass.objects.filter(pk=request.data["class_id"]).first()
            if not klass:
                raise ValidationError("Class not found.")
            ids |= set(klass.students.values_list("pk", flat=True))
        students = User.objects.filter(pk__in=ids, role=Role.STUDENT, is_active=True)
        created = 0
        for student in students:
            enrollment, was_created = Enrollment.objects.get_or_create(student=student, course=course)
            if not was_created and enrollment.status == Enrollment.Status.DROPPED:
                enrollment.status = Enrollment.Status.ACTIVE
                enrollment.save(update_fields=["status"])
                was_created = True
            created += int(was_created)
        record(request, "enroll_students", f"course:{course.pk}", {"count": created})
        return Response({"success": True, "enrolled": created})

    @action(detail=True, methods=["get"], url_path="students")
    def dashboard_students(self, request, pk=None):
        course = self.get_object()
        if not manages_course(request.user, course):
            raise PermissionDenied()
        rows = Enrollment.objects.filter(course=course).select_related("student").order_by("student__first_name")
        return Response(EnrollmentSerializer(rows, many=True).data)


class OwnedMixin:
    """Teachers manage only their own course content; students read enrolled, published content."""

    course_path = "course"

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsTeacherOrAdmin()]

    def scoped(self, qs):
        user = self.request.user
        if user.role == Role.ADMIN:
            return qs
        if user.role == Role.TEACHER:
            return qs.filter(**{f"{self.course_path}__teacher": user})
        if user.role == Role.STUDENT:
            ids = Enrollment.objects.filter(student=user).exclude(status="DROPPED").values("course_id")
            return qs.filter(**{f"{self.course_path}__in": ids})
        return qs.none()

    def check_owner(self, course):
        if not manages_course(self.request.user, course):
            raise PermissionDenied("You can only modify your own courses.")


class ModuleViewSet(OwnedMixin, viewsets.ModelViewSet):
    serializer_class = ModuleSerializer
    filterset_fields = ["course"]

    def get_queryset(self):
        return self.scoped(Module.objects.select_related("course"))

    def perform_create(self, serializer):
        self.check_owner(serializer.validated_data["course"])
        serializer.save()
        record(self.request, "module_create", f"module:{serializer.instance.pk}")


class ChapterViewSet(OwnedMixin, viewsets.ModelViewSet):
    serializer_class = ChapterSerializer
    course_path = "module__course"
    filterset_fields = ["module"]

    def get_queryset(self):
        return self.scoped(Chapter.objects.select_related("module__course"))

    def perform_create(self, serializer):
        self.check_owner(serializer.validated_data["module"].course)
        serializer.save()


class LessonViewSet(OwnedMixin, viewsets.ModelViewSet):
    serializer_class = LessonSerializer
    course_path = "module__course"
    filterset_fields = ["module", "module__course"]
    search_fields = ["title", "body"]

    def get_permissions(self):
        if self.action in ("complete", "progress"):
            return [IsStudent()]
        return super().get_permissions()

    def get_queryset(self):
        qs = Lesson.objects.select_related("module__course").prefetch_related("resources__transcript")
        qs = self.scoped(qs)
        if self.request.user.role == Role.STUDENT:
            qs = qs.filter(is_published=True)
        return qs

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        user = self.request.user
        if user.role == Role.STUDENT:
            ctx["progress"] = {p.lesson_id: p for p in LessonProgress.objects.filter(student=user)}
        return ctx

    def perform_create(self, serializer):
        self.check_owner(serializer.validated_data["module"].course)
        serializer.save()
        record(self.request, "lesson_create", f"lesson:{serializer.instance.pk}")

    def perform_update(self, serializer):
        self.check_owner(serializer.instance.module.course)
        serializer.save()
        record(self.request, "lesson_update", f"lesson:{serializer.instance.pk}")

    def perform_destroy(self, instance):
        self.check_owner(instance.module.course)
        instance.delete()

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        lesson = self.get_object()
        services.complete_lesson(request.user, lesson)
        return Response({"success": True})

    @action(detail=True, methods=["post"])
    def progress(self, request, pk=None):
        lesson = self.get_object()
        try:
            position, duration = float(request.data.get("position", 0)), float(request.data.get("duration", 0))
            watched = float(request.data.get("watched", 0))
        except (TypeError, ValueError):
            raise ValidationError("position and duration must be numbers.")
        p = services.update_video_progress(request.user, lesson, position, duration, watched)
        return Response({"video_position": p.video_position, "watch_percentage": p.watch_percentage, "completed": p.completed})


class ResourceViewSet(OwnedMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin,
                      mixins.UpdateModelMixin, viewsets.GenericViewSet):
    course_path = "lesson__module__course"
    filterset_fields = ["lesson", "kind"]

    def get_serializer_class(self):
        return ResourceUploadSerializer if self.action == "create" else ResourceSerializer

    def get_queryset(self):
        return self.scoped(LessonResource.objects.select_related("lesson__module__course").prefetch_related("transcript"))

    def create(self, request, *args, **kwargs):
        serializer = ResourceUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lesson = serializer.validated_data["lesson"]
        self.check_owner(lesson.module.course)
        upload = serializer.validated_data["file"]
        resource = serializer.save(size_bytes=upload.size)
        _post_upload(resource)
        record(request, "content_upload", f"resource:{resource.pk}", {"kind": resource.kind, "size": resource.size_bytes})
        return Response(ResourceSerializer(resource, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        self.check_owner(instance.lesson.module.course)
        instance.file.delete(save=False)
        instance.delete()


def _post_upload(resource: LessonResource) -> None:
    """Extract searchable text from PDFs and queue transcription for videos (both optional)."""
    from apps.ai_assistant import services as ai

    if resource.kind == LessonResource.Kind.PDF or resource.file.name.lower().endswith(".pdf"):
        resource.extracted_text = ai.extract_pdf_text(resource.file)
        resource.save(update_fields=["extracted_text"])
    if resource.kind == LessonResource.Kind.VIDEO and ai.transcription_available():
        ai.queue_transcription(resource)
