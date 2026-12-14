from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("subjects", views.SubjectViewSet, basename="subject")
router.register("classes", views.SchoolClassViewSet, basename="schoolclass")
router.register("timetable", views.TimetableViewSet, basename="timetable")
urlpatterns = router.urls
