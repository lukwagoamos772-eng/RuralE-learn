from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

router = DefaultRouter()
router.register("users", views.UserViewSet, basename="user")
router.register("parent-links", views.ParentLinkViewSet, basename="parent-link")

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view()),
    path("auth/login/", views.LoginView.as_view()),
    path("auth/logout/", views.LogoutView.as_view()),
    path("auth/refresh/", TokenRefreshView.as_view(authentication_classes=[], permission_classes=[])),
    path("auth/me/", views.MeView.as_view()),
    path("auth/change-password/", views.ChangePasswordView.as_view()),
    path("auth/forgot-password/", views.ForgotPasswordView.as_view()),
    path("auth/reset-password/", views.ResetPasswordView.as_view()),
    path("auth/verify-email/", views.VerifyEmailView.as_view()),
    path("auth/resend-verification/", views.ResendVerificationView.as_view()),
    path("auth/sessions/", views.SessionListView.as_view()),
    path("auth/sessions/<int:pk>/", views.SessionRevokeView.as_view()),
    path("students/", views.StudentListView.as_view()),
    path("teachers/", views.TeacherListView.as_view()),
    path("parents/", views.ParentListView.as_view()),
    path("parents/children/", views.ChildrenListView.as_view()),
    path("parents/children/<int:student_id>/overview/", views.ChildOverviewView.as_view()),
] + router.urls
