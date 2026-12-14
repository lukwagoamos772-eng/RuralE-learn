from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("courses", views.CourseViewSet, basename="course")
router.register("modules", views.ModuleViewSet, basename="module")
router.register("chapters", views.ChapterViewSet, basename="chapter")
router.register("lessons", views.LessonViewSet, basename="lesson")
router.register("resources", views.ResourceViewSet, basename="resource")
urlpatterns = router.urls
