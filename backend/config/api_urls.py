"""Aggregates every app's routes under /api/v1/."""
from django.urls import include, path

urlpatterns = [path("", include(f"apps.{app}.urls")) for app in (
    "core", "users", "academics", "courses", "assessments", "community", "library", "attendance", "certificates", "gamification",
    "audit", "system", "ai_assistant", "classroom", "reports")]
