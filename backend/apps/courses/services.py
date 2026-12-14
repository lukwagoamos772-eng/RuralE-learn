"""Progress, completion criteria and reward hooks."""
from django.db import transaction
from django.utils import timezone

from .models import Enrollment, Lesson, LessonProgress


def recalculate_enrollment(enrollment: Enrollment) -> Enrollment:
    """Completion = all required lessons done + required quizzes passed + required assignments submitted."""
    from apps.assessments.models import Assignment, Quiz, QuizAttempt, Submission

    if enrollment.status == Enrollment.Status.DROPPED:
        return enrollment
    course, student = enrollment.course, enrollment.student
    lessons = Lesson.objects.filter(module__course=course, is_published=True, is_required=True)
    quizzes = Quiz.objects.filter(course=course, is_published=True, is_required=True)
    assignments = Assignment.objects.filter(course=course, is_published=True, is_required=True)
    done_lessons = LessonProgress.objects.filter(student=student, lesson__in=lessons, completed=True).count()
    passed = QuizAttempt.objects.filter(student=student, quiz__in=quizzes, passed=True).values("quiz").distinct().count()
    submitted = Submission.objects.filter(student=student, assignment__in=assignments).values("assignment").distinct().count()
    total = lessons.count() + quizzes.count() + assignments.count()
    done = done_lessons + passed + submitted
    enrollment.completion_percentage = round(100 * done / total, 1) if total else 0.0
    newly_completed = total > 0 and done >= total and enrollment.status != Enrollment.Status.COMPLETED
    if newly_completed:
        enrollment.status = Enrollment.Status.COMPLETED
        enrollment.completed_at = timezone.now()
    enrollment.save(update_fields=["completion_percentage", "status", "completed_at"])
    if newly_completed:
        _on_course_completed(enrollment)
    return enrollment


def _on_course_completed(enrollment: Enrollment) -> None:
    from apps.certificates.services import issue_certificate
    from apps.community.services import notify
    from apps.gamification.services import award_points
    from apps.system.services import get_setting

    award_points(enrollment.student, "course_complete", f"course-complete:{enrollment.course_id}")
    notify(enrollment.student, "COURSE_COMPLETED", "Course completed", f"You completed {enrollment.course.title}.", "/student/certificates/")
    if enrollment.course.certificate_enabled and get_setting("certificates_enabled"):
        issue_certificate(enrollment)


def refresh_for(student, course) -> None:
    enrollment = Enrollment.objects.filter(student=student, course=course).select_related("course", "student").first()
    if enrollment:
        recalculate_enrollment(enrollment)


@transaction.atomic
def complete_lesson(student, lesson: Lesson) -> LessonProgress:
    from apps.gamification.services import award_points

    progress, _ = LessonProgress.objects.select_for_update().get_or_create(student=student, lesson=lesson)
    if not progress.completed:
        progress.completed, progress.completed_at = True, timezone.now()
        progress.save()
        award_points(student, "lesson_complete", f"lesson:{lesson.pk}")
    refresh_for(student, lesson.module.course)
    return progress


def update_video_progress(student, lesson: Lesson, position: float, duration: float, watched: float = 0) -> LessonProgress:
    progress, _ = LessonProgress.objects.get_or_create(student=student, lesson=lesson)
    position = max(0.0, position)
    progress.video_position = position
    if duration > 0:
        progress.watch_percentage = max(progress.watch_percentage, min(100.0, round(100 * position / duration, 1)))
    progress.time_spent_seconds += int(min(max(watched, 0), 120))  # cap per update so it cannot be inflated
    progress.save(update_fields=["video_position", "watch_percentage", "time_spent_seconds", "updated_at"])
    if duration > 0 and progress.watch_percentage >= 90 and not progress.completed:
        complete_lesson(student, lesson)
        progress.refresh_from_db()
    return progress
