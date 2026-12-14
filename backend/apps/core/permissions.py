"""Role permissions. Backend permissions are authoritative; the frontend only hides UI."""
from rest_framework.permissions import BasePermission


def role_required(*roles: str):
    class RolePermission(BasePermission):
        allowed_roles = roles

        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.is_active and user.role in roles)

    RolePermission.__name__ = "Is" + "Or".join(r.title() for r in roles)
    return RolePermission


IsAdmin = role_required("ADMIN")
IsTeacher = role_required("TEACHER")
IsStudent = role_required("STUDENT")
IsParent = role_required("PARENT")
IsTeacherOrAdmin = role_required("ADMIN", "TEACHER")
