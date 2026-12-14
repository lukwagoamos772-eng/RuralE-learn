from django.urls import path

from .consumers import ClassroomConsumer

websocket_urlpatterns = [path("ws/classroom/<int:room_id>/", ClassroomConsumer.as_asgi())]
