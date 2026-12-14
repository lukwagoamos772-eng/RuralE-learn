from django.urls import path

from . import views

urlpatterns = [
    path("ai/status/", views.AIStatusView.as_view()),
    path("ai/ask/", views.AskView.as_view()),
    path("ai/history/", views.HistoryView.as_view()),
    path("ai/daily-quiz/", views.DailyQuizMetaView.as_view()),
    path("ai/daily-quiz/generate/", views.DailyQuizGenerateView.as_view()),
    path("ai/daily-quiz/<int:pk>/submit/", views.DailyQuizSubmitView.as_view()),
    path("transcripts/<int:resource_id>/", views.TranscriptView.as_view()),
    path("transcripts/<int:resource_id>/start/", views.TranscriptStartView.as_view()),
    path("transcripts/<int:resource_id>/search/", views.TranscriptSearchView.as_view()),
]
