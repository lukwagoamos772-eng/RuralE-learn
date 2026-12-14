from rest_framework import serializers

from apps.courses.models import Enrollment

from .models import AttendanceRecord, AttendanceSession


class RecordSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    course_title = serializers.CharField(source="session.course.title", read_only=True)
    date = serializers.DateField(source="session.date", read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = ["id", "student", "student_name", "status", "note", "course_title", "date"]


class RecordInputSerializer(serializers.Serializer):
    student = serializers.IntegerField()
    status = serializers.ChoiceField(choices=AttendanceRecord.Status.choices)
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)


class SessionSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    records = RecordSerializer(many=True, read_only=True)
    entries = RecordInputSerializer(many=True, write_only=True, required=False)

    class Meta:
        model = AttendanceSession
        fields = ["id", "course", "course_title", "date", "topic", "records", "entries", "created_at"]
        read_only_fields = ["created_at"]

    def validate(self, attrs):
        course = attrs.get("course") or self.instance.course
        enrolled = set(Enrollment.objects.filter(course=course).exclude(status="DROPPED").values_list("student_id", flat=True))
        for entry in attrs.get("entries", []):
            if entry["student"] not in enrolled:
                raise serializers.ValidationError({"entries": [f"Student {entry['student']} is not enrolled in this course."]})
        return attrs
