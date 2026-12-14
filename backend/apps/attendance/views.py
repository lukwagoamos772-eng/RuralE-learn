from django.db import transaction
from django.db.models import Count, Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.audit.services import record
from apps.community.services import notify
from apps.core.permissions import IsStudent, IsTeacherOrAdmin
from apps.courses.access import manages_course
from apps.users.models import Role, User

from .models import AttendanceRecord, AttendanceSession
from .serializers import RecordSerializer, SessionSerializer


def attendance_summary(student) -> dict:
    agg = AttendanceRecord.objects.filter(student=student).aggregate(
        total=Count("id"), present=Count("id", filter=Q(status="PRESENT")), late=Count("id", filter=Q(status="LATE")), absent=Count("id", filter=Q(status="ABSENT")))
    attended = agg["present"] + agg["late"]
    agg["rate"] = round(100 * attended / agg["total"], 1) if agg["total"] else None
    return agg


def _attendance_bonus(student_id: int) -> None:
    """Bonus points for every 5th attended session (idempotent via ref_key)."""
    from apps.gamification.services import award_points

    attended = AttendanceRecord.objects.filter(student_id=student_id).exclude(status="ABSENT").count()
    if attended and attended % 5 == 0:
        award_points(User.objects.get(pk=student_id), "attendance_streak", f"attendance:{attended}")


class AttendanceSessionViewSet(viewsets.ModelViewSet):
    serializer_class = SessionSerializer
    permission_classes = [IsTeacherOrAdmin]
    filterset_fields = ["course", "date"]

    def get_queryset(self):
        qs = AttendanceSession.objects.select_related("course").prefetch_related("records__student", "records__session__course")
        return qs if self.request.user.role == Role.ADMIN else qs.filter(course__teacher=self.request.user)

    def _save_entries(self, session, entries):
        for e in entries:
            rec, _ = AttendanceRecord.objects.update_or_create(session=session, student_id=e["student"], defaults={"status": e["status"], "note": e.get("note", "")})
            if e["status"] != "ABSENT":
                _attendance_bonus(rec.student_id)
            if e["status"] == "ABSENT":
                student = User.objects.get(pk=e["student"])
                notify(student, "ATTENDANCE", "Marked absent", f"{session.course.title} on {session.date}", "/student/attendance/")
                for link in student.parent_links.select_related("parent"):
                    notify(link.parent, "ATTENDANCE", f"{student.full_name} was absent", f"{session.course.title} on {session.date}", "/parent/attendance/")

    @transaction.atomic
    def perform_create(self, serializer):
        if not manages_course(self.request.user, serializer.validated_data["course"]):
            raise PermissionDenied("You can only record attendance for your own courses.")
        entries = serializer.validated_data.pop("entries", [])
        session = serializer.save(created_by=self.request.user)
        self._save_entries(session, entries)
        record(self.request, "attendance_create", f"session:{session.pk}")

    @transaction.atomic
    def perform_update(self, serializer):
        entries = serializer.validated_data.pop("entries", [])
        session = serializer.save()
        self._save_entries(session, entries)


class MyAttendanceViewSet(viewsets.ViewSet):
    permission_classes = [IsStudent]

    def list(self, request):
        records = AttendanceRecord.objects.filter(student=request.user).select_related("session__course", "student").order_by("-session__date")[:200]
        return Response({"summary": attendance_summary(request.user), "records": RecordSerializer(records, many=True).data})
