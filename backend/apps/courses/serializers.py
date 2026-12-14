from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.core.validators import KIND_EXTENSIONS, max_upload_bytes, validate_upload
from apps.users.models import Role, User

from .models import Chapter, Course, Enrollment, Lesson, LessonProgress, LessonResource, Module


class CourseSerializer(serializers.ModelSerializer):
    teacher = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role=Role.TEACHER), required=False, allow_null=True)
    teacher_name = serializers.CharField(source="teacher.full_name", read_only=True, default="")
    subject_name = serializers.CharField(source="subject.name", read_only=True, default="")
    lesson_count = serializers.IntegerField(read_only=True, default=0)
    enrolled_count = serializers.IntegerField(read_only=True, default=0)
    is_enrolled = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()
    enrollment_status = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = ["id", "title", "slug", "description", "subject", "subject_name", "teacher", "teacher_name", "status", "certificate_enabled",
                  "prerequisites", "lesson_count", "enrolled_count", "is_enrolled", "progress", "enrollment_status", "created_at"]
        read_only_fields = ["slug", "status", "created_at"]

    def _enrollment(self, obj):
        return self.context.get("enrollments", {}).get(obj.pk)

    def get_is_enrolled(self, obj) -> bool:
        e = self._enrollment(obj)
        return bool(e and e.status != Enrollment.Status.DROPPED)

    def get_progress(self, obj) -> float:
        e = self._enrollment(obj)
        return e.completion_percentage if e else 0.0

    def get_enrollment_status(self, obj):
        e = self._enrollment(obj)
        return e.status if e else None


class ModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Module
        fields = ["id", "course", "title", "description", "order"]


class ChapterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Chapter
        fields = ["id", "module", "title", "order"]


class ResourceSerializer(serializers.ModelSerializer):
    stream_url = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()
    transcript_status = serializers.SerializerMethodField()

    class Meta:
        model = LessonResource
        fields = ["id", "lesson", "title", "kind", "size_bytes", "allow_download", "uploaded_at", "stream_url", "download_url", "transcript_status"]
        read_only_fields = ["size_bytes", "uploaded_at"]

    def get_stream_url(self, obj) -> str:
        return f"/files/resources/{obj.pk}/"

    def get_download_url(self, obj):
        user = self.context["request"].user if "request" in self.context else None
        if obj.allow_download or (user and user.role in (Role.ADMIN, Role.TEACHER)):
            return f"/files/resources/{obj.pk}/?download=1"
        return None

    def get_transcript_status(self, obj):
        t = getattr(obj, "transcript", None)
        return t.status if t else None


class ResourceUploadSerializer(serializers.ModelSerializer):
    file = serializers.FileField()

    class Meta:
        model = LessonResource
        fields = ["lesson", "title", "kind", "file", "allow_download"]

    def validate(self, attrs):
        kind = attrs.get("kind", LessonResource.Kind.DOCUMENT)
        try:
            validate_upload(attrs["file"], KIND_EXTENSIONS[kind], max_upload_bytes(kind))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"file": exc.messages})
        return attrs


class LessonSerializer(serializers.ModelSerializer):
    resources = ResourceSerializer(many=True, read_only=True)
    completed = serializers.SerializerMethodField()
    video_position = serializers.SerializerMethodField()
    course = serializers.IntegerField(source="module.course_id", read_only=True)

    class Meta:
        model = Lesson
        fields = ["id", "module", "course", "chapter", "title", "kind", "body", "order", "duration_minutes", "is_required", "is_published",
                  "resources", "completed", "video_position"]

    def _progress(self, obj):
        return self.context.get("progress", {}).get(obj.pk)

    def get_completed(self, obj) -> bool:
        p = self._progress(obj)
        return bool(p and p.completed)

    def get_video_position(self, obj) -> float:
        p = self._progress(obj)
        return p.video_position if p else 0.0


class EnrollmentSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    student_name = serializers.CharField(source="student.full_name", read_only=True)

    class Meta:
        model = Enrollment
        fields = ["id", "student", "student_name", "course", "course_title", "status", "enrolled_at", "completed_at", "completion_percentage"]
        read_only_fields = fields
