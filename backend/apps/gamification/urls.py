from django.urls import path

from . import views

urlpatterns = [path("gamification/me/", views.MyGamificationView.as_view()), path("gamification/leaderboard/", views.LeaderboardView.as_view())]
