from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record
from apps.core.permissions import IsAdmin, IsTeacherOrAdmin
from apps.courses.access import manages_course
from apps.courses.models import Enrollment
from apps.users.models import Role, User

from .models import Announcement, ForumCategory, ForumPost, ForumThread, Message, Notification, PostReport, SystemFeedback
from .serializers import (AnnouncementSerializer, CategorySerializer, MessageSerializer, NotificationSerializer, PostSerializer, PublicFeedbackSerializer,
                          ReportSerializer, SystemFeedbackSerializer, ThreadSerializer)
from .services import contacts_for, notify

AUDIENCE_ROLE = {"STUDENTS": Role.STUDENT, "TEACHERS": Role.TEACHER, "PARENTS": Role.PARENT}


class AnnouncementViewSet(viewsets.ModelViewSet):
    serializer_class = AnnouncementSerializer
    filterset_fields = ["course", "audience"]
    search_fields = ["title", "body"]

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsTeacherOrAdmin()]

    def get_queryset(self):
        qs = Announcement.objects.select_related("author", "course")
        user = self.request.user
        if user.role == Role.ADMIN:
            return qs
        if user.role == Role.TEACHER:
            return qs.filter(Q(author=user) | Q(course__teacher=user) | Q(course__isnull=True, audience__in=["ALL", "TEACHERS"]))
        if user.role == Role.STUDENT:
            ids = Enrollment.objects.filter(student=user).values_list("course_id", flat=True)
            return qs.filter(Q(course__in=ids) | Q(course__isnull=True, audience__in=["ALL", "STUDENTS"]))
        ids = Enrollment.objects.filter(student__parent_links__parent=user).values_list("course_id", flat=True)
        return qs.filter(Q(course__in=ids) | Q(course__isnull=True, audience__in=["ALL", "PARENTS"]))

    def perform_create(self, serializer):
        user, course = self.request.user, serializer.validated_data.get("course")
        if user.role == Role.TEACHER and (course is None or not manages_course(user, course)):
            raise PermissionDenied("Teachers can only post announcements for their own courses.")
        ann = serializer.save(author=user)
        recipients = User.objects.filter(is_active=True).exclude(pk=user.pk)
        if course:
            recipients = recipients.filter(Q(enrollments__course=course) | Q(child_links__student__enrollments__course=course)).distinct()
        elif ann.audience in AUDIENCE_ROLE:
            recipients = recipients.filter(role=AUDIENCE_ROLE[ann.audience])
        for r in recipients[:2000]:
            notify(r, "ANNOUNCEMENT", ann.title, ann.body[:200], "/")
        record(self.request, "announcement_create", f"announcement:{ann.pk}")

    def _own(self, obj):
        if self.request.user.role == Role.TEACHER and obj.author_id != self.request.user.id:
            raise PermissionDenied()

    def perform_update(self, serializer):
        self._own(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._own(instance)
        instance.delete()


class MessageViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = MessageSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        user = self.request.user
        qs = Message.objects.filter(Q(sender=user) | Q(recipient=user)).select_related("sender", "recipient")
        other = self.request.query_params.get("with")
        if other:
            qs = qs.filter(Q(sender_id=other) | Q(recipient_id=other))
        return qs

    def perform_create(self, serializer):
        msg = serializer.save(sender=self.request.user)
        notify(msg.recipient, "MESSAGE", f"New message from {self.request.user.full_name}", msg.body[:100], "/")

    @action(detail=False, methods=["get"])
    def conversations(self, request):
        """Latest message per conversation partner, with unread counts."""
        user, seen, rows = request.user, set(), []
        for m in Message.objects.filter(Q(sender=user) | Q(recipient=user)).select_related("sender", "recipient").order_by("-created_at")[:500]:
            partner = m.recipient if m.sender_id == user.id else m.sender
            if partner.id in seen:
                continue
            seen.add(partner.id)
            rows.append({"user": partner.id, "name": partner.full_name, "role": partner.role, "last_message": m.body[:80], "last_at": m.created_at,
                         "unread": Message.objects.filter(sender=partner, recipient=user, read_at__isnull=True).count()})
        return Response(rows)

    @action(detail=False, methods=["get"])
    def contacts(self, request):
        return Response([{"id": u.id, "name": u.full_name, "role": u.role} for u in contacts_for(request.user).order_by("first_name")[:300]])

    @action(detail=False, methods=["post"], url_path="mark-read")
    def mark_read(self, request):
        n = Message.objects.filter(recipient=request.user, sender_id=request.data.get("with"), read_at__isnull=True).update(read_at=timezone.now())
        return Response({"updated": n})


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    filterset_fields = ["is_read", "kind"]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        return Response({"count": self.get_queryset().filter(is_read=False).count(), "unread_messages": Message.objects.filter(recipient=request.user, read_at__isnull=True).count()})

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        self.get_queryset().filter(pk=pk).update(is_read=True)
        return Response({"success": True})

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request):
        return Response({"updated": self.get_queryset().filter(is_read=False).update(is_read=True)})


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = ForumCategory.objects.all()
    serializer_class = CategorySerializer

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsAdmin()]


class ThreadViewSet(viewsets.ModelViewSet):
    serializer_class = ThreadSerializer
    filterset_fields = ["category", "course"]
    search_fields = ["title"]

    def get_queryset(self):
        qs = ForumThread.objects.select_related("author").annotate(post_count=Count("posts"))
        user = self.request.user
        if user.role == Role.ADMIN:
            return qs
        allowed = Enrollment.objects.filter(student=user).values_list("course_id", flat=True) if user.role == Role.STUDENT else []
        return qs.filter(Q(course__isnull=True) | Q(course__in=allowed) | Q(course__teacher=user))

    def perform_create(self, serializer):
        course = serializer.validated_data.get("course")
        user = self.request.user
        if course and not (manages_course(user, course) or Enrollment.objects.filter(student=user, course=course).exists()):
            raise PermissionDenied("Join the course to post in its discussion.")
        first = serializer.validated_data.pop("first_post")
        thread = serializer.save(author=user)
        ForumPost.objects.create(thread=thread, author=user, body=first)

    def perform_update(self, serializer):
        if self.request.user.role == Role.STUDENT or self.request.user.role == Role.PARENT:
            raise PermissionDenied()
        serializer.save()

    def perform_destroy(self, instance):
        if self.request.user.role not in (Role.ADMIN, Role.TEACHER) and instance.author_id != self.request.user.id:
            raise PermissionDenied()
        record(self.request, "thread_delete", f"thread:{instance.pk}")
        instance.delete()

    @action(detail=True, methods=["post"])
    def lock(self, request, pk=None):
        if request.user.role not in (Role.ADMIN, Role.TEACHER):
            raise PermissionDenied()
        thread = self.get_object()
        thread.locked = not thread.locked
        thread.save(update_fields=["locked"])
        record(request, "thread_lock", f"thread:{thread.pk}", {"locked": thread.locked})
        return Response({"locked": thread.locked})


class PostViewSet(viewsets.ModelViewSet):
    serializer_class = PostSerializer
    filterset_fields = ["thread"]

    def get_queryset(self):
        thread_ids = ThreadViewSet.get_queryset(self).values("pk")  # reuse thread visibility rules
        return ForumPost.objects.filter(thread__in=thread_ids).select_related("author").annotate(like_count=Count("likes"))

    def perform_create(self, serializer):
        thread = serializer.validated_data["thread"]
        if not ThreadViewSet.get_queryset(self).filter(pk=thread.pk).exists():
            raise PermissionDenied()
        if thread.locked and self.request.user.role not in (Role.ADMIN, Role.TEACHER):
            raise ValidationError("This discussion is locked.")
        serializer.save(author=self.request.user)

    def perform_update(self, serializer):
        if serializer.instance.author_id != self.request.user.id:
            raise PermissionDenied()
        serializer.save()

    def perform_destroy(self, instance):
        if self.request.user.role not in (Role.ADMIN, Role.TEACHER) and instance.author_id != self.request.user.id:
            raise PermissionDenied()
        record(self.request, "post_delete", f"post:{instance.pk}")
        instance.delete()

    @action(detail=True, methods=["post"])
    def like(self, request, pk=None):
        post = self.get_object()
        if post.likes.filter(pk=request.user.pk).exists():
            post.likes.remove(request.user)
        else:
            post.likes.add(request.user)
        return Response({"liked": post.likes.filter(pk=request.user.pk).exists(), "like_count": post.likes.count()})

    @action(detail=True, methods=["post"])
    def report(self, request, pk=None):
        post = self.get_object()
        reason = str(request.data.get("reason", "")).strip()[:300]
        if not reason:
            raise ValidationError({"reason": ["Please describe the problem."]})
        PostReport.objects.get_or_create(post=post, reporter=request.user, defaults={"reason": reason})
        return Response({"success": True}, status=status.HTTP_201_CREATED)


class ReportViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Moderation queue for teachers/admins."""

    serializer_class = ReportSerializer
    permission_classes = [IsTeacherOrAdmin]
    filterset_fields = ["resolved"]

    def get_queryset(self):
        return PostReport.objects.select_related("post", "reporter")

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        self.get_queryset().filter(pk=pk).update(resolved=True)
        return Response({"success": True})


class SuspendUserView(APIView):
    """Moderation: suspend a user (admin only)."""

    permission_classes = [IsAdmin]

    def post(self, request, pk):
        user = User.objects.filter(pk=pk).exclude(pk=request.user.pk).first()
        if not user:
            raise ValidationError("User not found.")
        user.is_active = False
        user.save(update_fields=["is_active"])
        record(request, "user_suspend", f"user:{user.pk}")
        return Response({"success": True})


class SystemFeedbackViewSet(viewsets.ModelViewSet):
    """Real user feedback from students, parents, and teachers, controlled by admins."""

    serializer_class = SystemFeedbackSerializer
    filterset_fields = ["role", "status"]
    search_fields = ["message", "user__first_name", "user__last_name", "user__username"]

    def get_permissions(self):
        if self.action == "public":
            return [AllowAny()]
        if self.action in ("remove", "restore"):
            return [IsAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = SystemFeedback.objects.select_related("user", "moderated_by")
        user = self.request.user
        if self.action == "public":
            return qs.filter(status=SystemFeedback.Status.PUBLISHED, user__is_active=True)
        if user.role == Role.ADMIN:
            return qs
        return qs.filter(user=user)

    def perform_create(self, serializer):
        user = self.request.user
        if user.role not in (Role.STUDENT, Role.PARENT, Role.TEACHER):
            raise PermissionDenied("Only students, parents, and teachers can submit feedback.")
        name = user.first_name or user.username
        thanks = (
            f"Thank you, {name}! We appreciate you sharing your {user.role.lower()} experience. "
            "Your feedback helps RuralLearn serve our school community better."
        )
        fb = serializer.save(
            user=user,
            role=user.role,
            status=SystemFeedback.Status.PUBLISHED,
            appreciation_note=thanks,
        )
        notify(user, "FEEDBACK_THANKS", "Thank you for your feedback!", thanks, f"/{user.role.lower()}/feedback/")
        record(self.request, "feedback_create", f"feedback:{fb.pk}", {"rating": fb.rating, "role": user.role})

    def perform_update(self, serializer):
        instance = serializer.instance
        if self.request.user.role != Role.ADMIN and instance.user_id != self.request.user.id:
            raise PermissionDenied()
        if instance.status == SystemFeedback.Status.REMOVED and self.request.user.role != Role.ADMIN:
            raise ValidationError("Feedback removed by an administrator cannot be edited.")
        serializer.save()

    def perform_destroy(self, instance):
        if self.request.user.role != Role.ADMIN and instance.user_id != self.request.user.id:
            raise PermissionDenied()
        record(self.request, "feedback_delete", f"feedback:{instance.pk}")
        instance.delete()

    @action(detail=False, methods=["get"], permission_classes=[AllowAny], authentication_classes=[])
    def public(self, request):
        qs = SystemFeedback.objects.filter(status=SystemFeedback.Status.PUBLISHED, user__is_active=True).select_related("user")
        role = request.query_params.get("role", "").upper()
        if role in (Role.STUDENT, Role.PARENT, Role.TEACHER):
            qs = qs.filter(role=role)
        agg = qs.aggregate(avg=Avg("rating"), total=Count("id"))
        avg = round(float(agg["avg"]), 1) if agg["avg"] is not None else None
        return Response({
            "count": agg["total"] or 0,
            "average_rating": avg,
            "results": PublicFeedbackSerializer(qs[:12], many=True).data,
        })

    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def remove(self, request, pk=None):
        """Admin removes biased or inappropriate feedback from public display."""
        fb = self.get_object()
        reason = str(request.data.get("reason", "")).strip()[:300] or "Removed by administrator (biased or unconstructive)."
        fb.status = SystemFeedback.Status.REMOVED
        fb.removed_reason = reason
        fb.moderated_by = request.user
        fb.moderated_at = timezone.now()
        fb.save(update_fields=["status", "removed_reason", "moderated_by", "moderated_at", "updated_at"])
        record(request, "feedback_remove", f"feedback:{fb.pk}", {"reason": reason})
        return Response(SystemFeedbackSerializer(fb).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def restore(self, request, pk=None):
        """Admin restores previously removed feedback to the homepage."""
        fb = self.get_object()
        fb.status = SystemFeedback.Status.PUBLISHED
        fb.removed_reason = ""
        fb.moderated_by = request.user
        fb.moderated_at = timezone.now()
        fb.save(update_fields=["status", "removed_reason", "moderated_by", "moderated_at", "updated_at"])
        record(request, "feedback_restore", f"feedback:{fb.pk}")
        return Response(SystemFeedbackSerializer(fb).data)
