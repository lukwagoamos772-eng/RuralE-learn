"""Aggregations for dashboards, analytics and exports. All functions take already-authorised subjects."""
import csv
import io
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from apps.assessments.models import Assignment, Quiz, QuizAttempt, Submission
from apps.attendance.models import AttendanceRecord
from apps.audit.models import AuditLog
from apps.courses.models import Course, Enrollment, Lesson, LessonProgress
from apps.users.models import Role, User


def public_stats() -> dict:
    return {"students": User.objects.filter(role=Role.STUDENT, is_active=True).count(), "teachers": User.objects.filter(role=Role.TEACHER, is_active=True).count(),
            "courses": Course.objects.filter(status="PUBLISHED").count(), "lessons": Lesson.objects.filter(is_published=True, module__course__status="PUBLISHED").count(),
            "assessments": Quiz.objects.filter(is_published=True).count() + Assignment.objects.filter(is_published=True).count()}


def attendance_stats(student) -> dict:
    from apps.attendance.views import attendance_summary

    return attendance_summary(student)


def student_overview(student) -> dict:
    """Used by the student dashboard and, read-only, by linked parents."""
    enrollments = Enrollment.objects.filter(student=student).exclude(status="DROPPED").select_related("course")
    submissions = Submission.objects.filter(student=student).select_related("assignment__course").order_by("-submitted_at")[:8]
    attempts = QuizAttempt.objects.filter(student=student, submitted_at__isnull=False).select_related("quiz").order_by("-submitted_at")[:8]
    from apps.system.services import letter_grade

    return {
        "student": {"id": student.id, "name": student.full_name},
        "courses": [{"id": e.course_id, "title": e.course.title, "status": e.status, "progress": e.completion_percentage} for e in enrollments],
        "attendance": attendance_stats(student),
        "quiz_results": [{"quiz": a.quiz.title, "percentage": a.percentage if a.quiz.show_results_immediately else None, "passed": a.passed if a.quiz.show_results_immediately else None,
                          "grade": letter_grade(a.percentage) if a.quiz.show_results_immediately else None, "date": a.submitted_at} for a in attempts],
        "assignment_results": [{"assignment": s.assignment.title, "course": s.assignment.course.title, "status": s.status, "marks": s.marks if s.status == "GRADED" else None,
                                "max_marks": s.assignment.max_marks, "date": s.submitted_at} for s in submissions],
    }


def student_dashboard(user) -> dict:
    from apps.community.models import Notification
    from apps.gamification import services as gm
    from apps.library.models import LibraryResource

    now = timezone.now()
    data = student_overview(user)
    course_ids = [c["id"] for c in data["courses"]]
    submitted = set(Submission.objects.filter(student=user).values_list("assignment_id", flat=True))
    upcoming = Assignment.objects.filter(course__in=course_ids, is_published=True, due_date__gte=now).exclude(pk__in=submitted).select_related("course").order_by("due_date")[:5]
    quizzes = Quiz.objects.filter(course__in=course_ids, is_published=True).filter(Q(available_until__isnull=True) | Q(available_until__gte=now))[:5]
    last = LessonProgress.objects.filter(student=user).select_related("lesson__module__course").order_by("-updated_at").first()
    subjects = Course.objects.filter(pk__in=course_ids).values_list("subject", flat=True)
    data.update({
        "upcoming_assignments": [{"id": a.id, "title": a.title, "due_date": a.due_date, "course": a.course.title} for a in upcoming],
        "upcoming_quizzes": [{"id": q.id, "title": q.title, "available_until": q.available_until} for q in quizzes],
        "continue": {"lesson": last.lesson_id, "title": last.lesson.title, "course": last.lesson.module.course.title} if last else None,
        "points": gm.total_points(user), "rank": gm.rank_of(user),
        "learning_minutes": round((LessonProgress.objects.filter(student=user).aggregate(t=Sum("time_spent_seconds"))["t"] or 0) / 60),
        "unread_notifications": Notification.objects.filter(user=user, is_read=False).count(),
        "recommended": [{"id": r.id, "title": r.title, "category": r.category} for r in LibraryResource.objects.filter(subject__in=subjects)[:4]],
    })
    return data


def teacher_dashboard(user) -> dict:
    courses = Course.objects.filter(teacher=user)
    enrollments = Enrollment.objects.filter(course__in=courses).exclude(status="DROPPED")
    pending = Submission.objects.filter(assignment__course__in=courses, status="SUBMITTED")
    per_course = courses.annotate(students=Count("enrollments", distinct=True), avg_progress=Avg("enrollments__completion_percentage"))
    quiz_avg = QuizAttempt.objects.filter(quiz__course__in=courses, submitted_at__isnull=False).values("quiz__course__title").annotate(avg=Avg("percentage"))
    att = AttendanceRecord.objects.filter(session__course__in=courses).aggregate(total=Count("id"), ok=Count("id", filter=~Q(status="ABSENT")))
    return {
        "counts": {"courses": courses.count(), "students": enrollments.values("student").distinct().count(), "pending_grading": pending.count(),
                   "assignments": Assignment.objects.filter(course__in=courses).count(), "quizzes": Quiz.objects.filter(course__in=courses).count()},
        "attendance_rate": round(100 * att["ok"] / att["total"], 1) if att["total"] else None,
        "course_progress": [{"label": c.title, "value": round(c.avg_progress or 0, 1), "students": c.students} for c in per_course],
        "quiz_performance": [{"label": r["quiz__course__title"], "value": round(r["avg"], 1)} for r in quiz_avg],
        "recent_submissions": [{"id": s.id, "student": s.student.full_name, "assignment": s.assignment.title, "date": s.submitted_at}
                               for s in pending.select_related("student", "assignment").order_by("-submitted_at")[:6]],
        "weak_lessons": _weak_lessons(courses, {c.pk: c.students for c in per_course}),
    }


def _weak_lessons(courses, students_by_course: dict) -> list:
    """Required lessons with the lowest completion rate among enrolled students."""
    rows = (Lesson.objects.filter(module__course__in=courses, is_published=True, is_required=True)
            .annotate(done=Count("progress", filter=Q(progress__completed=True))).select_related("module__course"))
    out = []
    for lesson in rows:
        total = students_by_course.get(lesson.module.course_id)
        if total:
            out.append({"label": f"{lesson.title} ({lesson.module.course.title})", "value": round(100 * lesson.done / total, 1)})
    return sorted(out, key=lambda r: r["value"])[:5]


def admin_dashboard() -> dict:
    week = timezone.now() - timedelta(days=7)
    by_role = {r["role"]: r["n"] for r in User.objects.values("role").annotate(n=Count("id"))}
    media = sum(f.stat().st_size for f in Path(settings.MEDIA_ROOT).rglob("*") if f.is_file())
    top_courses = Course.objects.annotate(n=Count("enrollments")).order_by("-n")[:5]
    return {
        "counts": {"users": User.objects.count(), "students": by_role.get("STUDENT", 0), "teachers": by_role.get("TEACHER", 0), "parents": by_role.get("PARENT", 0),
                   "courses": Course.objects.count(), "lessons": Lesson.objects.count(), "assignments": Assignment.objects.count(), "quizzes": Quiz.objects.count(),
                   "active_users": User.objects.filter(last_login__gte=week).count()},
        "users_by_role": [{"label": k.title(), "value": v} for k, v in by_role.items()],
        "top_courses": [{"label": c.title, "value": c.n} for c in top_courses],
        "recent_registrations": [{"id": u.id, "name": u.full_name, "role": u.role, "date": u.date_joined} for u in User.objects.order_by("-date_joined")[:6]],
        "recent_audit": [{"id": a.id, "user": a.username, "action": a.action, "resource": a.resource, "date": a.created_at} for a in AuditLog.objects.all()[:8]],
        "storage_bytes": media,
    }


def parent_dashboard(user) -> dict:
    from apps.users.views import linked_children

    return {"children": [student_overview(c) for c in linked_children(user)]}


# ------------------------------------------------------------------ exports
def _course_scope(user):
    qs = Course.objects.all()
    return qs if user.role == Role.ADMIN else qs.filter(teacher=user)


def report_rows(kind: str, user, params) -> tuple[str, list[str], list[list]]:
    from apps.system.services import letter_grade

    courses = _course_scope(user)
    if params.get("course"):
        courses = courses.filter(pk=params["course"])
    if kind == "student_performance":
        qs = Enrollment.objects.filter(course__in=courses).select_related("student", "course")
        if params.get("student"):
            qs = qs.filter(student_id=params["student"])
        rows = []
        for e in qs:
            avg = QuizAttempt.objects.filter(student=e.student, quiz__course=e.course, submitted_at__isnull=False).aggregate(a=Avg("percentage"))["a"]
            rows.append([e.student.full_name, e.course.title, e.status, e.completion_percentage, round(avg, 1) if avg is not None else "", letter_grade(avg) if avg is not None else ""])
        return "Student Performance Report", ["Student", "Course", "Status", "Progress %", "Quiz average %", "Grade"], rows
    if kind == "course_performance":
        rows = [[c.title, c.teacher.full_name if c.teacher else "", c.n, round(c.avg or 0, 1), c.done] for c in
                courses.annotate(n=Count("enrollments", distinct=True), avg=Avg("enrollments__completion_percentage"),
                                 done=Count("enrollments", filter=Q(enrollments__status="COMPLETED"), distinct=True))]
        return "Course Performance Report", ["Course", "Teacher", "Enrolled", "Average progress %", "Completed"], rows
    if kind == "attendance":
        rows = [[r.session.date, r.session.course.title, r.student.full_name, r.status, r.note] for r in
                AttendanceRecord.objects.filter(session__course__in=courses).select_related("session__course", "student").order_by("-session__date")[:5000]]
        return "Attendance Report", ["Date", "Course", "Student", "Status", "Note"], rows
    if kind == "quiz":
        rows = [[a.quiz.title, a.student.full_name, a.attempt_number, a.score, a.max_score, a.percentage, "Pass" if a.passed else "Fail", a.time_taken_seconds] for a in
                QuizAttempt.objects.filter(quiz__course__in=courses, submitted_at__isnull=False).select_related("quiz", "student")[:5000]]
        return "Quiz Report", ["Quiz", "Student", "Attempt", "Score", "Max", "%", "Result", "Seconds"], rows
    if kind == "assignment":
        rows = [[s.assignment.title, s.student.full_name, s.status, s.marks if s.marks is not None else "", s.assignment.max_marks, s.submitted_at.date()] for s in
                Submission.objects.filter(assignment__course__in=courses).select_related("assignment", "student")[:5000]]
        return "Assignment Report", ["Assignment", "Student", "Status", "Marks", "Max", "Submitted"], rows
    if user.role != Role.ADMIN:
        raise PermissionError
    if kind == "usage":
        d = admin_dashboard()
        return "Usage Report", ["Metric", "Value"], [[k.replace("_", " ").title(), v] for k, v in d["counts"].items()] + [["Storage bytes", d["storage_bytes"]]]
    if kind == "teacher":
        rows = [[t.full_name, t.n_courses, t.n_students] for t in User.objects.filter(role=Role.TEACHER).annotate(
            n_courses=Count("taught_courses", distinct=True), n_students=Count("taught_courses__enrollments__student", distinct=True))]
        return "Teacher Report", ["Teacher", "Courses", "Students"], rows
    if kind == "system":
        d = admin_dashboard()
        return "System Report", ["Item", "Value"], [["Version", settings.APP_VERSION], ["Users", d["counts"]["users"]], ["Courses", d["counts"]["courses"]], ["Storage bytes", d["storage_bytes"]]]
    raise KeyError(kind)


def to_csv(headers, rows) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([("'" + c if isinstance(c, str) and c[:1] in ("=", "+", "-", "@") else c) for c in row])  # neutralise spreadsheet formula injection
    return buf.getvalue()


def to_html(title, headers, rows) -> str:
    from django.utils.html import escape

    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return (f"<!doctype html><html lang='en'><meta charset='utf-8'><title>{escape(title)}</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:2rem}table{border-collapse:collapse;width:100%}th,td{border:1px solid #bbb;padding:.4rem .6rem;text-align:left}"
            f"th{{background:#eee}}</style><h1>{escape(title)}</h1><p>Generated {timezone.localtime():%Y-%m-%d %H:%M}</p><table><tr>{head}</tr>{body}</table>"
            "<p><button onclick='window.print()'>Print</button></p></html>")


def to_pdf(title, headers, rows) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), title=title)
    table = Table([headers] + [[str(c) for c in r] for r in rows[:1000]], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
    doc.build([Paragraph(title, getSampleStyleSheet()["Title"]), Spacer(1, 12), table])
    return buf.getvalue()
