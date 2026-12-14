from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.core.validators import KIND_EXTENSIONS, max_upload_bytes, validate_upload

from .models import LibraryResource


class LibrarySerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True, default="")
    file = serializers.FileField(write_only=True, required=False)
    view_url = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = LibraryResource
        fields = ["id", "title", "description", "category", "subject", "subject_name", "author", "year", "file", "allow_download", "download_count",
                  "view_url", "download_url", "created_at"]
        read_only_fields = ["download_count", "created_at"]

    def get_view_url(self, obj) -> str:
        return f"/files/library/{obj.pk}/"

    def get_download_url(self, obj):
        return f"/files/library/{obj.pk}/?download=1" if obj.allow_download else None

    def validate(self, attrs):
        if self.instance is None and not attrs.get("file"):
            raise serializers.ValidationError({"file": ["A file is required."]})
        if attrs.get("file"):
            kind = "OTHER" if attrs.get("category") == "VIDEO" else "EBOOK"
            allowed = KIND_EXTENSIONS["OTHER"] if kind == "OTHER" else KIND_EXTENSIONS["EBOOK"] | KIND_EXTENSIONS["IMAGE"]
            try:
                validate_upload(attrs["file"], allowed, max_upload_bytes("VIDEO" if attrs.get("category") == "VIDEO" else "DOCUMENT"))
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"file": exc.messages})
        return attrs
