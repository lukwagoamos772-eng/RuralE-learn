from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Role

ROLE_HOME = {Role.ADMIN: "/admin/dashboard/", Role.TEACHER: "/teacher/dashboard/", Role.STUDENT: "/student/dashboard/", Role.PARENT: "/parent/dashboard/"}


def issue_tokens(user) -> dict:
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def send_verification_email(user) -> None:
    token = signing.dumps({"uid": user.pk}, salt="verify-email")
    link = f"{settings.SITE_URL}/verify-email/?token={token}"
    send_mail("Verify your RuralLearn email", f"Hello {user.full_name},\n\nVerify your email: {link}\n", settings.DEFAULT_FROM_EMAIL,
              [user.email], fail_silently=True)


def read_verification_token(token: str, max_age: int = 3 * 24 * 3600):
    return signing.loads(token, salt="verify-email", max_age=max_age)["uid"]


def send_password_reset_email(user) -> None:
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f"{settings.SITE_URL}/reset-password/?uid={uid}&token={token}"
    send_mail("Reset your RuralLearn password", f"Use this link within one hour: {link}\nIgnore this email if you did not request it.",
              settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
