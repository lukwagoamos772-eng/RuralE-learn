from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("attendance/sessions", views.AttendanceSessionViewSet, basename="attendance-session")
router.register("attendance/mine", views.MyAttendanceViewSet, basename="attendance-mine")
urlpatterns = router.urls
