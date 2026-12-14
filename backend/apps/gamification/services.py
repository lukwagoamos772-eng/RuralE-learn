from django.db.models import Sum

from apps.users.models import Role

BADGES = {
    "first-lesson": ("First Lesson", "Completed your first lesson."),
    "quiz-starter": ("Quiz Starter", "Submitted your first quiz."),
    "perfect-score": ("Perfect Score", "Scored 100% on a quiz."),
    "course-finisher": ("Course Finisher", "Completed a course."),
    "consistent-learner": ("Consistent Learner", "Earned points on 5 different days."),
    "top-performer": ("Top Performer", "Reached the top 3 of the leaderboard."),
}


def points_for(reason: str) -> int:
    from apps.system.services import get_setting

    return int(get_setting("points").get(reason, 0))


def total_points(user) -> int:
    from .models import PointEvent

    return PointEvent.objects.filter(user=user).aggregate(t=Sum("points"))["t"] or 0


def award_points(user, reason: str, ref_key: str, points: int | None = None) -> bool:
    """Idempotent: the same (user, ref_key) is only ever rewarded once."""
    from .models import PointEvent

    if user.role != Role.STUDENT:
        return False
    _, created = PointEvent.objects.get_or_create(user=user, ref_key=ref_key, defaults={"reason": reason, "points": points if points is not None else points_for(reason)})
    if created:
        check_badges(user)
    return created


def _grant(user, code: str) -> None:
    from .models import Badge, UserBadge

    name, desc = BADGES[code]
    badge, _ = Badge.objects.get_or_create(code=code, defaults={"name": name, "description": desc})
    obj, created = UserBadge.objects.get_or_create(user=user, badge=badge)
    if created:
        from apps.community.services import notify

        notify(user, "BADGE", f"Badge earned: {name}", desc, "/student/achievements/")


def check_badges(user) -> None:
    from apps.assessments.models import QuizAttempt
    from apps.courses.models import Enrollment, LessonProgress

    from .models import PointEvent

    if LessonProgress.objects.filter(student=user, completed=True).exists():
        _grant(user, "first-lesson")
    attempts = QuizAttempt.objects.filter(student=user, submitted_at__isnull=False)
    if attempts.exists():
        _grant(user, "quiz-starter")
    if attempts.filter(percentage=100).exists():
        _grant(user, "perfect-score")
    if Enrollment.objects.filter(student=user, status="COMPLETED").exists():
        _grant(user, "course-finisher")
    days = {d.date() for d in PointEvent.objects.filter(user=user).values_list("created_at", flat=True)}
    if len(days) >= 5:
        _grant(user, "consistent-learner")
    top = [row["user"] for row in leaderboard(3)]
    if user.pk in top and total_points(user) >= 100:
        _grant(user, "top-performer")


def leaderboard(limit: int = 10):
    from .models import PointEvent

    rows = PointEvent.objects.values("user", "user__first_name", "user__last_name", "user__username").annotate(total=Sum("points")).order_by("-total")[:limit]
    return [{"rank": i + 1, "user": r["user"], "name": f"{r['user__first_name']} {r['user__last_name']}".strip() or r["user__username"], "points": r["total"]}
            for i, r in enumerate(rows)]


def rank_of(user):
    mine = total_points(user)
    if not mine:
        return None
    from .models import PointEvent

    better = PointEvent.objects.values("user").annotate(t=Sum("points")).filter(t__gt=mine).count()
    return better + 1
