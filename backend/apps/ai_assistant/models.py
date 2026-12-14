from django.conf import settings
from django.db import models
from django.utils import timezone


class AIConversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_conversations")
    course = models.ForeignKey("courses.Course", on_delete=models.CASCADE, related_name="ai_conversations")
    question = models.TextField()
    answer = models.TextField()
    sources = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Transcript(models.Model):
    class Status(models.TextChoices):
        QUEUED = "QUEUED"
        PROCESSING = "PROCESSING"
        COMPLETED = "COMPLETED"
        FAILED = "FAILED"

    resource = models.OneToOneField("courses.LessonResource", on_delete=models.CASCADE, related_name="transcript")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED)
    language = models.CharField(max_length=10, blank=True)
    text = models.TextField(blank=True)
    segments = models.JSONField(default=list, blank=True)  # [{"start": 1.2, "end": 4.0, "text": "..."}]
    error = models.CharField(max_length=300, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def to_vtt(self) -> str:
        def stamp(sec: float) -> str:
            ms = int(round(sec * 1000))
            return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"

        lines = ["WEBVTT", ""]
        for i, seg in enumerate(self.segments, 1):
            lines += [str(i), f"{stamp(seg['start'])} --> {stamp(seg['end'])}", seg["text"].strip(), ""]
        return "\n".join(lines)


class DailyQuizChallenge(models.Model):
    """5-question daily AI quiz challenge generated via Ollama for a course, department, and year."""

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_quiz_challenges")
    course = models.ForeignKey("courses.Course", null=True, blank=True, on_delete=models.SET_NULL, related_name="daily_quiz_challenges")
    subject = models.ForeignKey("academics.Subject", null=True, blank=True, on_delete=models.SET_NULL, related_name="daily_quiz_challenges")
    department = models.CharField(max_length=120, blank=True)
    academic_year = models.CharField(max_length=30, blank=True)
    challenge_date = models.DateField(default=timezone.localdate, db_index=True)
    model_name = models.CharField(max_length=80, blank=True)
    questions = models.JSONField(default=list)
    answers = models.JSONField(default=dict, blank=True)
    score = models.PositiveSmallIntegerField(default=0)
    max_score = models.PositiveSmallIntegerField(default=5)
    percentage = models.FloatField(default=0)
    points_awarded = models.PositiveSmallIntegerField(default=0)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-challenge_date", "-created_at"]
        indexes = [models.Index(fields=["student", "challenge_date"])]
