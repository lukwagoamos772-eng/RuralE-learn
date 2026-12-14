from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("classroom", views.ClassroomViewSet, basename="classroom")
urlpatterns = router.urls
