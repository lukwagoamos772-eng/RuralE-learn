from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("certificates", views.CertificateViewSet, basename="certificate")
urlpatterns = [path("certificates/verify/<str:certificate_id>/", views.VerifyCertificateView.as_view())] + router.urls
