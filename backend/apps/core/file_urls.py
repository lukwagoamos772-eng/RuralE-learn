from django.urls import path

from apps.courses import file_views as cv

from . import views

urlpatterns = [
    path("resources/<int:pk>/", cv.resource_file),
    path("resources/<int:pk>/captions.vtt", cv.resource_captions),
    path("submissions/<int:pk>/", views.submission_file),
    path("library/<int:pk>/", views.library_file),
    path("messages/<int:pk>/", views.message_file),
]
