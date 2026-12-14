"""WebRTC signalling over Django Channels. Media flows peer-to-peer on the LAN (mesh topology, small groups)."""
import uuid

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone

from apps.courses.access import can_access_content

from .models import Classroom, ClassroomParticipant


class ClassroomConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.user = self.scope["user"]
        self.room_id = int(self.scope["url_route"]["kwargs"]["room_id"])
        self.group = f"classroom_{self.room_id}"
        self.peer_id = uuid.uuid4().hex[:10]
        self.joined = False
        if not self.user.is_authenticated or not await self._allowed():
            await self.close(code=4403)
            return
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        self.joined = True
        await self._record_join()
        await self.send_json({"type": "welcome", "peer": self.peer_id, "name": self.user.full_name})
        await self.channel_layer.group_send(self.group, {"type": "relay", "payload": {"type": "peer_joined", "peer": self.peer_id, "name": self.user.full_name}, "sender": self.peer_id})

    async def disconnect(self, code):
        if getattr(self, "joined", False):
            await self.channel_layer.group_send(self.group, {"type": "relay", "payload": {"type": "peer_left", "peer": self.peer_id}, "sender": self.peer_id})
            await self.channel_layer.group_discard(self.group, self.channel_name)
            await self._record_leave()

    async def receive_json(self, content, **kwargs):
        kind = content.get("type")
        if kind == "chat":
            text = str(content.get("text", ""))[:1000]
            payload = {"type": "chat", "peer": self.peer_id, "name": self.user.full_name, "text": text}
            await self.channel_layer.group_send(self.group, {"type": "relay", "payload": payload, "sender": None})
        elif kind in ("signal", "hello"):  # directed WebRTC messages (offer/answer/candidate) or presence reply
            payload = {"type": kind, "from": self.peer_id, "name": self.user.full_name, "data": content.get("data")}
            await self.channel_layer.group_send(self.group, {"type": "relay", "payload": payload, "to": content.get("to"), "sender": self.peer_id})

    async def relay(self, event):
        if event.get("sender") == self.peer_id and event["payload"]["type"] in ("peer_joined", "peer_left"):
            return
        if event.get("to") and event["to"] != self.peer_id:
            return
        await self.send_json(event["payload"])

    @database_sync_to_async
    def _allowed(self) -> bool:
        room = Classroom.objects.select_related("course").filter(pk=self.room_id, is_active=True).first()
        return bool(room and can_access_content(self.user, room.course))

    @database_sync_to_async
    def _record_join(self):
        ClassroomParticipant.objects.create(classroom_id=self.room_id, user=self.user)

    @database_sync_to_async
    def _record_leave(self):
        ClassroomParticipant.objects.filter(classroom_id=self.room_id, user=self.user, left_at__isnull=True).update(left_at=timezone.now())
