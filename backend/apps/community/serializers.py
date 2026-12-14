from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.core.validators import KIND_EXTENSIONS, max_upload_bytes, validate_upload
from apps.users.models import User

from .models import Announcement, ForumCategory, ForumPost, ForumThread, Message, Notification, PostReport, SystemFeedback
from .services import can_message


class AnnouncementSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.full_name", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True, default="")

    class Meta:
        model = Announcement
        fields = ["id", "author", "author_name", "course", "course_title", "title", "body", "audience", "pinned", "created_at"]
        read_only_fields = ["author", "created_at"]


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.full_name", read_only=True)
    recipient_name = serializers.CharField(source="recipient.full_name", read_only=True)
    recipient = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(is_active=True))
    attachment = serializers.FileField(write_only=True, required=False)
    attachment_url = serializers.SerializerMethodField()
    mine = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ["id", "sender", "sender_name", "recipient", "recipient_name", "body", "attachment", "attachment_url", "created_at", "read_at", "mine"]
        read_only_fields = ["sender", "created_at", "read_at"]

    def get_attachment_url(self, obj):
        return f"/files/messages/{obj.pk}/" if obj.attachment else None

    def get_mine(self, obj) -> bool:
        return obj.sender_id == self.context["request"].user.id

    def validate(self, attrs):
        user = self.context["request"].user
        if not can_message(user, attrs["recipient"]):
            raise serializers.ValidationError({"recipient": ["You are not allowed to message this user."]})
        if attrs.get("attachment"):
            try:
                validate_upload(attrs["attachment"], KIND_EXTENSIONS["DOCUMENT"] | KIND_EXTENSIONS["IMAGE"], max_upload_bytes("DOCUMENT"))
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"attachment": exc.messages})
        return attrs


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "kind", "title", "body", "link", "is_read", "created_at"]
        read_only_fields = fields


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ForumCategory
        fields = ["id", "name", "description"]


class ThreadSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.full_name", read_only=True)
    post_count = serializers.IntegerField(read_only=True, default=0)
    first_post = serializers.CharField(write_only=True, max_length=5000)

    class Meta:
        model = ForumThread
        fields = ["id", "category", "course", "author", "author_name", "title", "locked", "created_at", "post_count", "first_post"]
        read_only_fields = ["author", "locked", "created_at"]


class PostSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.full_name", read_only=True)
    author_role = serializers.CharField(source="author.role", read_only=True)
    like_count = serializers.IntegerField(read_only=True, default=0)
    liked = serializers.SerializerMethodField()

    class Meta:
        model = ForumPost
        fields = ["id", "thread", "author", "author_name", "author_role", "parent", "body", "created_at", "like_count", "liked"]
        read_only_fields = ["author", "created_at"]

    def get_liked(self, obj) -> bool:
        return obj.likes.filter(pk=self.context["request"].user.pk).exists()


class ReportSerializer(serializers.ModelSerializer):
    post_body = serializers.CharField(source="post.body", read_only=True)
    reporter_name = serializers.CharField(source="reporter.full_name", read_only=True)

    class Meta:
        model = PostReport
        fields = ["id", "post", "post_body", "reporter_name", "reason", "resolved", "created_at"]
        read_only_fields = ["resolved", "created_at"]


class SystemFeedbackSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.full_name", read_only=True)
    moderated_by_name = serializers.CharField(source="moderated_by.full_name", read_only=True, default="")

    class Meta:
        model = SystemFeedback
        fields = ["id", "user", "user_name", "role", "rating", "message", "status", "removed_reason",
                  "moderated_by_name", "moderated_at", "appreciation_note", "created_at", "updated_at"]
        read_only_fields = ["user", "role", "status", "removed_reason", "moderated_by_name", "moderated_at",
                            "appreciation_note", "created_at", "updated_at"]

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value

    def validate_message(self, value):
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise serializers.ValidationError("Please share at least 10 characters about your experience.")
        return cleaned


class PublicFeedbackSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.full_name", read_only=True)
    role = serializers.SerializerMethodField()

    class Meta:
        model = SystemFeedback
        fields = ["id", "name", "role", "rating", "message", "created_at"]

    def get_role(self, obj) -> str:
        return obj.role.title()
