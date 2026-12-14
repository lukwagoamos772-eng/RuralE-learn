from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.contrib.auth.models import update_last_login
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.db.models import Q
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit.services import record
from apps.core.exceptions import error_response
from apps.core.permissions import IsAdmin, IsParent, IsTeacherOrAdmin

from .models import ParentStudentLink, Role, User
from .serializers import (AdminUserSerializer, ChangePasswordSerializer, LoginSerializer, ParentLinkSerializer, ProfileUpdateSerializer,
                          RegisterSerializer, ResetPasswordSerializer, UserSerializer)
from .services import ROLE_HOME, issue_tokens, read_verification_token, send_password_reset_email, send_verification_email


def _session_login(request, user):
    django_login(request._request, user, backend="django.contrib.auth.backends.ModelBackend")


def _auth_payload(user, tokens):
    return {"success": True, "user": UserSerializer(user).data, "tokens": tokens, "redirect": ROLE_HOME[user.role]}


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        from apps.system.services import get_setting

        if not get_setting("allow_registration"):
            return error_response("Self-registration is currently disabled.", 403)
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        send_verification_email(user)
        record(request, "register", f"user:{user.pk}", {"role": user.role, "identifier": user.username}, user=user)
        _session_login(request, user)
        return Response(_auth_payload(user, issue_tokens(user)), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ident = serializer.validated_data["identifier"].strip()
        user = User.objects.filter(Q(email__iexact=ident) | Q(username__iexact=ident)).first()
        if user and user.is_locked():
            record(request, "login_blocked", f"user:{user.pk}", {"identifier": ident})
            return error_response("Too many failed attempts. Please try again later.", 429)
        if not user or not user.is_active or not user.check_password(serializer.validated_data["password"]):
            if user:
                user.failed_logins += 1
                if user.failed_logins >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
                    user.locked_until = timezone.now() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
                    user.failed_logins = 0
                user.save(update_fields=["failed_logins", "locked_until"])
            record(request, "login_failed", "", {"identifier": ident})
            return error_response("Invalid login credentials.", 401)
        if settings.REQUIRE_EMAIL_VERIFICATION and not user.email_verified and user.role != Role.ADMIN:
            return error_response("Please verify your email address before logging in.", 403)
        user.failed_logins, user.locked_until = 0, None
        user.save(update_fields=["failed_logins", "locked_until"])
        update_last_login(None, user)
        _session_login(request, user)
        record(request, "login", f"user:{user.pk}", user=user)
        return Response(_auth_payload(user, issue_tokens(user)))


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        refresh = request.data.get("refresh") if hasattr(request.data, "get") else None
        if refresh:
            try:
                RefreshToken(refresh).blacklist()
            except TokenError:
                pass
        actor = request._request.user
        if actor.is_authenticated:
            record(request, "logout", f"user:{actor.pk}", user=actor)
        django_logout(request._request)
        return Response({"success": True})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save()
        for token in OutstandingToken.objects.filter(user=request.user):
            BlacklistedToken.objects.get_or_create(token=token)
        record(request, "password_change", f"user:{request.user.pk}")
        return Response({"success": True, "message": "Password changed. Please log in again."})


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            send_password_reset_email(user)
            record(request, "password_reset_requested", f"user:{user.pk}", user=user)
        return Response({"success": True, "message": "If that email is registered, a reset link has been sent."})


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        from django.contrib.auth import password_validation

        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            user = User.objects.get(pk=force_str(urlsafe_base64_decode(data["uid"])))
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            user = None
        if user is None or not default_token_generator.check_token(user, data["token"]):
            return error_response("This reset link is invalid or has expired.", 400)
        try:
            password_validation.validate_password(data["new_password"], user)
        except Exception as exc:  # noqa: BLE001
            return error_response("Password too weak.", 400, {"new_password": list(getattr(exc, "messages", []))})
        user.set_password(data["new_password"])
        user.failed_logins, user.locked_until = 0, None
        user.save()
        record(request, "password_reset", f"user:{user.pk}", user=user)
        return Response({"success": True, "message": "Password has been reset. You can now log in."})


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        try:
            uid = read_verification_token(str(request.data.get("token", "")))
        except signing.BadSignature:
            return error_response("This verification link is invalid or has expired.", 400)
        updated = User.objects.filter(pk=uid).update(email_verified=True)
        return Response({"success": bool(updated), "message": "Email verified."})


class ResendVerificationView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        if not request.user.email_verified:
            send_verification_email(request.user)
        return Response({"success": True})


class SessionListView(APIView):
    """Device/session management based on outstanding refresh tokens."""

    def get(self, request):
        blacklisted = BlacklistedToken.objects.filter(token__user=request.user).values_list("token_id", flat=True)
        tokens = OutstandingToken.objects.filter(user=request.user, expires_at__gt=timezone.now()).exclude(id__in=blacklisted).order_by("-created_at")[:20]
        return Response([{"id": t.id, "created_at": t.created_at, "expires_at": t.expires_at} for t in tokens])


class SessionRevokeView(APIView):
    def delete(self, request, pk):
        token = OutstandingToken.objects.filter(pk=pk, user=request.user).first()
        if not token:
            return error_response("Session not found.", 404)
        BlacklistedToken.objects.get_or_create(token=token)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserViewSet(viewsets.ModelViewSet):
    """Administrator user management."""

    queryset = User.objects.all().order_by("-date_joined")
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdmin]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["date_joined", "last_login", "username"]

    def perform_create(self, serializer):
        user = serializer.save()
        record(self.request, "user_create", f"user:{user.pk}", {"role": user.role})

    def perform_update(self, serializer):
        old_role = serializer.instance.role
        user = serializer.save()
        record(self.request, "role_change" if old_role != user.role else "user_update", f"user:{user.pk}", {"from": old_role, "to": user.role})

    def perform_destroy(self, instance):
        if instance.pk == self.request.user.pk:
            raise ValidationError("You cannot delete your own account.")
        record(self.request, "user_delete", f"user:{instance.pk}")
        instance.delete()

    def _set_active(self, request, value: bool):
        user = self.get_object()
        if user.pk == request.user.pk and not value:
            return error_response("You cannot deactivate your own account.", 400)
        user.is_active = value
        user.save(update_fields=["is_active"])
        record(request, "user_activate" if value else "user_deactivate", f"user:{user.pk}")
        return Response(AdminUserSerializer(user).data)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        return self._set_active(request, True)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        return self._set_active(request, False)

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        from django.contrib.auth import password_validation

        user = self.get_object()
        password = str(request.data.get("password", ""))
        try:
            password_validation.validate_password(password, user)
        except Exception as exc:  # noqa: BLE001
            return error_response("Password too weak.", 400, {"password": list(getattr(exc, "messages", []))})
        user.set_password(password)
        user.failed_logins, user.locked_until = 0, None
        user.save()
        record(request, "admin_password_reset", f"user:{user.pk}")
        return Response({"success": True})


class ParentLinkViewSet(viewsets.ModelViewSet):
    queryset = ParentStudentLink.objects.select_related("parent", "student")
    serializer_class = ParentLinkSerializer
    permission_classes = [IsAdmin]
    filterset_fields = ["parent", "student"]


class RoleListView(generics.ListAPIView):
    """Lists users of one role. Admins see all; teachers see students in their courses."""

    role = Role.STUDENT
    serializer_class = UserSerializer
    search_fields = ["username", "email", "first_name", "last_name"]

    def get_permissions(self):
        return [IsTeacherOrAdmin()] if self.role in (Role.STUDENT, Role.TEACHER) else [IsAdmin()]

    def get_queryset(self):
        qs = User.objects.filter(role=self.role, is_active=True).order_by("first_name", "last_name")
        user = self.request.user
        if user.role == Role.TEACHER:
            if self.role == Role.STUDENT:
                qs = qs.filter(enrollments__course__teacher=user).distinct()
            else:
                qs = qs.filter(pk=user.pk)
        return qs


class StudentListView(RoleListView):
    role = Role.STUDENT


class TeacherListView(RoleListView):
    role = Role.TEACHER


class ParentListView(RoleListView):
    role = Role.PARENT


def linked_children(parent):
    return User.objects.filter(parent_links__parent=parent, role=Role.STUDENT).distinct()


class ChildrenListView(generics.ListAPIView):
    permission_classes = [IsParent]
    serializer_class = UserSerializer

    def get_queryset(self):
        return linked_children(self.request.user)


class ChildOverviewView(APIView):
    permission_classes = [IsParent]

    def get(self, request, student_id):
        child = linked_children(request.user).filter(pk=student_id).first()
        if child is None:
            return error_response("Not found.", 404)  # never reveal unrelated students
        from apps.reports.services import student_overview

        return Response(student_overview(child))
