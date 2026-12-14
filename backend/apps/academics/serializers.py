from rest_framework import serializers

from apps.users.models import Role, User

from .models import SchoolClass, Subject, TimetableEntry


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = ["id", "name", "code", "description"]


class SchoolClassSerializer(serializers.ModelSerializer):
    students = serializers.PrimaryKeyRelatedField(many=True, queryset=User.objects.filter(role=Role.STUDENT), required=False)
    class_teacher_name = serializers.CharField(source="class_teacher.full_name", read_only=True, default="")
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = SchoolClass
        fields = ["id", "name", "academic_year", "class_teacher", "class_teacher_name", "students", "student_count"]

    def get_student_count(self, obj) -> int:
        return obj.students.count()


class TimetableSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    class_name = serializers.CharField(source="school_class.name", read_only=True)
    teacher_name = serializers.CharField(source="teacher.full_name", read_only=True, default="")
    weekday_name = serializers.CharField(source="get_weekday_display", read_only=True)

    class Meta:
        model = TimetableEntry
        fields = ["id", "school_class", "class_name", "course", "course_title", "teacher", "teacher_name", "room", "weekday", "weekday_name",
                  "start_time", "end_time"]

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError({"end_time": ["End time must be after start time."]})
        return attrs
