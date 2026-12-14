"""Send "assignment due soon" notifications. Schedule daily (cron / Windows Task Scheduler): python manage.py send_reminders"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.assessments.models import Assignment, Submission
from apps.community.models import Notification
from apps.community.services import notify
from apps.courses.models import Enrollment


class Command(BaseCommand):
    help = "Notify students of assignments due within 24 hours that they have not submitted."

    def handle(self, *args, **options):
        now = timezone.now()
        sent = 0
        for a in Assignment.objects.filter(is_published=True, due_date__gt=now, due_date__lte=now + timedelta(hours=24)).select_related("course"):
            submitted = set(Submission.objects.filter(assignment=a).values_list("student_id", flat=True))
            for e in Enrollment.objects.filter(course=a.course, status="ACTIVE").exclude(student_id__in=submitted).select_related("student"):
                marker = f"(ref A{a.pk})"
                if Notification.objects.filter(user=e.student, kind="ASSIGNMENT_DUE", body__endswith=marker).exists():
                    continue
                notify(e.student, "ASSIGNMENT_DUE", "Assignment due soon", f"{a.title} is due {a.due_date:%d %b %H:%M}. {marker}", "/student/assignments/")
                sent += 1
        self.stdout.write(self.style.SUCCESS(f"{sent} reminder(s) sent."))
