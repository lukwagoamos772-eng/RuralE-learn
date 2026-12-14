from django.conf import settings
from django.db import models

from apps.core.validators import UploadTo


class LibraryResource(models.Model):
    class Category(models.TextChoices):
        EBOOK = "EBOOK", "E-book"
        NOTES = "NOTES", "Notes"
        PAST_PAPER = "PAST_PAPER", "Past paper"
        VIDEO = "VIDEO", "Video"
        DOWNLOAD = "DOWNLOAD", "Download"
        RESOURCE = "RESOURCE", "Learning resource"

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=12, choices=Category.choices, db_index=True)
    subject = models.ForeignKey("academics.Subject", null=True, blank=True, on_delete=models.SET_NULL, related_name="library_resources")
    author = models.CharField(max_length=150, blank=True)
    year = models.PositiveIntegerField(null=True, blank=True)
    file = models.FileField(upload_to=UploadTo("library"))
    allow_download = models.BooleanField(default=True)
    download_count = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
