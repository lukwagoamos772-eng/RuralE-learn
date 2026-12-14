from django.urls import path

from . import views

urlpatterns = [
    path("analytics/public-stats/", views.PublicStatsView.as_view()),
    path("analytics/dashboard/", views.DashboardView.as_view()),
    path("reports/<str:kind>/", views.ReportView.as_view()),
]
