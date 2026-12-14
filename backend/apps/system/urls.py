from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("system/backups", views.BackupViewSet, basename="backup")

urlpatterns = [
    path("system/settings/", views.SettingsView.as_view()),
    path("system/public/", views.PublicSettingsView.as_view()),
    path("system/health/", views.HealthView.as_view()),
] + router.urls
