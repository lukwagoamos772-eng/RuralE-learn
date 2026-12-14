from apps.users.models import Role

from .models import Enrollment


def manages_course(user, course) -> bool:
    return bool(user.is_authenticated and (user.role == Role.ADMIN or (user.role == Role.TEACHER and course.teacher_id == user.id)))


def is_enrolled(user, course) -> bool:
    return bool(user.is_authenticated and user.role == Role.STUDENT
                and Enrollment.objects.filter(student=user, course=course).exclude(status=Enrollment.Status.DROPPED).exists())


def can_access_content(user, course) -> bool:
    return manages_course(user, course) or is_enrolled(user, course)
