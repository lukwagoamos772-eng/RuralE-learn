from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("announcements", views.AnnouncementViewSet, basename="announcement")
router.register("messages", views.MessageViewSet, basename="message")
router.register("notifications", views.NotificationViewSet, basename="notification")
router.register("forum/categories", views.CategoryViewSet, basename="forum-category")
router.register("forum/threads", views.ThreadViewSet, basename="forum-thread")
router.register("forum/posts", views.PostViewSet, basename="forum-post")
router.register("forum/reports", views.ReportViewSet, basename="forum-report")
router.register("feedback", views.SystemFeedbackViewSet, basename="feedback")
urlpatterns = [path("forum/suspend/<int:pk>/", views.SuspendUserView.as_view())] + router.urls
