from apps.users.models import Role, User

PREF_BY_KIND = {"ASSIGNMENT_GRADED": "assignment_alerts", "ASSIGNMENT_DUE": "assignment_alerts", "QUIZ_RESULT": "quiz_alerts",
                "QUIZ_AVAILABLE": "quiz_alerts", "ANNOUNCEMENT": "announcements", "MESSAGE": "messages"}


def notify(user, kind: str, title: str, body: str = "", link: str = ""):
    """Create an in-app notification, respecting the user's alert preferences."""
    from .models import Notification

    pref = PREF_BY_KIND.get(kind)
    if pref and user.preferences.get(pref) is False:
        return None
    note = Notification.objects.create(user=user, kind=kind, title=title[:200], body=body[:500], link=link[:200])
    _maybe_email(user, title, body)
    return note


def _maybe_email(user, title: str, body: str) -> None:
    """Optional email copy: only when the user opted in AND the administrator enabled email notifications."""
    if user.preferences.get("email_notifications") is not True or not user.email:
        return
    try:
        from django.conf import settings
        from django.core.mail import send_mail

        from apps.system.services import get_setting

        if get_setting("notifications_email_enabled"):
            send_mail(f"RuralLearn: {title}", body or title, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
    except Exception:  # noqa: BLE001 - email must never break the action that triggered it
        pass


def can_message(sender, recipient) -> bool:
    from apps.courses.models import Enrollment

    if sender.pk == recipient.pk or not recipient.is_active:
        return False
    if Role.ADMIN in (sender.role, recipient.role):
        return True
    pair = {sender.role, recipient.role}
    if sender.role == Role.TEACHER and recipient.role == Role.TEACHER:
        return True
    if pair == {Role.STUDENT, Role.TEACHER}:
        student, teacher = (sender, recipient) if sender.role == Role.STUDENT else (recipient, sender)
        return Enrollment.objects.filter(student=student, course__teacher=teacher).exists()
    if pair == {Role.PARENT, Role.TEACHER}:
        parent, teacher = (sender, recipient) if sender.role == Role.PARENT else (recipient, sender)
        return Enrollment.objects.filter(student__parent_links__parent=parent, course__teacher=teacher).exists()
    return False


def contacts_for(user):
    """Users this person is allowed to message."""
    if user.role == Role.ADMIN:
        return User.objects.filter(is_active=True).exclude(pk=user.pk)
    admins = User.objects.filter(role=Role.ADMIN, is_active=True)
    if user.role == Role.STUDENT:
        return (User.objects.filter(role=Role.TEACHER, taught_courses__enrollments__student=user) | admins).distinct()
    if user.role == Role.PARENT:
        return (User.objects.filter(role=Role.TEACHER, taught_courses__enrollments__student__parent_links__parent=user) | admins).distinct()
    students = User.objects.filter(role=Role.STUDENT, enrollments__course__teacher=user)
    parents = User.objects.filter(role=Role.PARENT, child_links__student__enrollments__course__teacher=user)
    teachers = User.objects.filter(role=Role.TEACHER, is_active=True).exclude(pk=user.pk)
    return (students | parents | teachers | admins).distinct()
