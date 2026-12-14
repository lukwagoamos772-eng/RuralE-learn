from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    ADMIN = "ADMIN", "Administrator"
    TEACHER = "TEACHER", "Teacher"
    STUDENT = "STUDENT", "Student"
    PARENT = "PARENT", "Parent"


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", Role.ADMIN)
        extra_fields.setdefault("email_verified", True)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    email = models.EmailField("email address", unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT, db_index=True)
    phone = models.CharField(max_length=30, blank=True)
    bio = models.TextField(blank=True)
    email_verified = models.BooleanField(default=False)
    failed_logins = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    preferences = models.JSONField(default=dict, blank=True)

    objects = UserManager()

    class Meta:
        indexes = [models.Index(fields=["role", "is_active"])]

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        super().save(*args, **kwargs)

    @property
    def full_name(self) -> str:
        return self.get_full_name() or self.username

    def is_locked(self) -> bool:
        return bool(self.locked_until and self.locked_until > timezone.now())

    def __str__(self) -> str:
        return f"{self.full_name} ({self.role})"


class ParentStudentLink(models.Model):
    """Explicit parent-child relationship; the only source of parent authorization."""

    parent = models.ForeignKey(User, on_delete=models.CASCADE, related_name="child_links", limit_choices_to={"role": Role.PARENT})
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="parent_links", limit_choices_to={"role": Role.STUDENT})
    relationship = models.CharField(max_length=40, blank=True, default="Parent")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["parent", "student"], name="uniq_parent_student")]

    def __str__(self) -> str:
        return f"{self.parent_id} -> {self.student_id}"
