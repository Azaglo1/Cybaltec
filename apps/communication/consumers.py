import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

logger = logging.getLogger(__name__)


class ChatConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for live chat."""

    async def connect(self):
        self.room_id = self.scope["url_route"]["kwargs"]["room_id"]
        self.room_group_name = f"chat_{self.room_id}"
        self.user = self.scope["user"]
        self.is_agent = hasattr(self.user, "chat_agent") if self.user.is_authenticated else False

        # Verify room exists and user has access
        has_access = await self.check_room_access()
        if not has_access:
            await self.close(code=4003)
            return

        # Join room group
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

        # Notify others of join
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "user_joined",
                "user_id": self.user.id if self.user.is_authenticated else None,
                "user_name": self.get_user_display_name(),
                "is_agent": self.is_agent,
            }
        )

        # Send current room state
        await self.send_room_state()

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

        # Notify others of leave
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "user_left",
                "user_id": self.user.id if self.user.is_authenticated else None,
                "user_name": self.get_user_display_name(),
                "is_agent": self.is_agent,
            }
        )

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message_type = data.get("type")

            if message_type == "message":
                await self.handle_message(data)
            elif message_type == "typing":
                await self.handle_typing(data)
            elif message_type == "read":
                await self.handle_read_receipt(data)
            elif message_type == "agent_assign":
                await self.handle_agent_assign(data)
            elif message_type == "transfer":
                await self.handle_transfer(data)
            elif message_type == "close":
                await self.handle_close(data)
            elif message_type == "get_history":
                await self.send_chat_history(data.get("before_id"))
        except json.JSONDecodeError:
            logger.error("Invalid JSON received")

    async def handle_message(self, data):
        content = data.get("content", "").strip()
        message_type = data.get("message_type", "text")
        file_data = data.get("file")

        if not content and message_type == "text":
            return

        # Save message
        message = await self.save_message(content, message_type, file_data)

        # Broadcast to room
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "chat_message",
                "message": await self.serialize_message(message),
            }
        )

        # Update room last message time
        await self.update_room_last_message()

        # If from client and no agent assigned, notify available agents
        if not self.is_agent and message.is_from_client:
            await self.notify_available_agents(message)

    async def handle_typing(self, data):
        is_typing = data.get("is_typing", False)
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "user_typing",
                "user_id": self.user.id if self.user.is_authenticated else None,
                "user_name": self.get_user_display_name(),
                "is_agent": self.is_agent,
                "is_typing": is_typing,
            }
        )

    async def handle_read_receipt(self, data):
        message_id = data.get("message_id")
        await self.mark_message_read(message_id)

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "message_read",
                "message_id": message_id,
                "user_id": self.user.id if self.user.is_authenticated else None,
                "is_agent": self.is_agent,
            }
        )

    async def handle_agent_assign(self, data):
        if not self.is_agent:
            return

        agent_id = data.get("agent_id")
        success = await self.assign_agent_to_room(agent_id)

        if success:
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "agent_assigned",
                    "agent_id": agent_id,
                    "agent_name": await self.get_agent_name(agent_id),
                }
            )

    async def handle_transfer(self, data):
        if not self.is_agent:
            return

        new_agent_id = data.get("agent_id")
        reason = data.get("reason", "")

        success = await self.transfer_room(new_agent_id, reason)

        if success:
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "room_transferred",
                    "new_agent_id": new_agent_id,
                    "new_agent_name": await self.get_agent_name(new_agent_id),
                    "reason": reason,
                }
            )

    async def handle_close(self, data):
        if not self.is_agent:
            return

        rating = data.get("rating")
        feedback = data.get("feedback", "")

        await self.close_room(rating, feedback)

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "room_closed",
                "closed_by": self.get_user_display_name(),
                "rating": rating,
                "feedback": feedback,
            }
        )

    # Database operations
    @database_sync_to_async
    def check_room_access(self):
        from apps.communication.models import ChatRoom, ChatAgent

        try:
            room = ChatRoom.objects.get(pk=self.room_id)

            if self.is_agent:
                agent = ChatAgent.objects.get(user=self.user)
                # Agents can access waiting rooms or their assigned rooms
                return room.status == "waiting" or room.agent == agent
            else:
                # Clients can only access their own room
                # For anonymous, we'd need session-based tracking
                return True  # Simplified for now
        except ChatRoom.DoesNotExist:
            return False

    @database_sync_to_async
    def save_message(self, content, message_type, file_data):
        from apps.communication.models import ChatRoom, ChatMessage, ChatAgent

        room = ChatRoom.objects.get(pk=self.room_id)

        if self.is_agent:
            agent = ChatAgent.objects.get(user=self.user)
            message = ChatMessage.objects.create(
                room=room,
                sender=self.user,
                message_type=message_type,
                content=content,
                is_from_client=False,
            )
        else:
            message = ChatMessage.objects.create(
                room=room,
                client_name=self.user.get_full_name() if self.user.is_authenticated else "Visitor",
                client_email=self.user.email if self.user.is_authenticated else "",
                message_type=message_type,
                content=content,
                is_from_client=True,
            )

        if file_data:
            # Handle file upload (base64 encoded)
            import base64
            from django.core.files.base import ContentFile
            file_content = base64.b64decode(file_data["data"])
            message.file.save(file_data["name"], ContentFile(file_content))
            message.file_name = file_data["name"]
            message.file_size = len(file_content)
            message.save()

        return message

    @database_sync_to_async
    def serialize_message(self, message):
        return {
            "id": message.id,
            "room_id": message.room_id,
            "sender_id": message.sender_id,
            "sender_name": message.sender.get_full_name() if message.sender else message.client_name,
            "is_from_client": message.is_from_client,
            "message_type": message.message_type,
            "content": message.content,
            "file_url": message.file.url if message.file else None,
            "file_name": message.file_name,
            "file_size": message.file_size,
            "created_at": message.created_at.isoformat(),
            "is_read_by_agent": message.is_read_by_agent,
            "is_read_by_client": message.is_read_by_client,
        }

    @database_sync_to_async
    def update_room_last_message(self):
        from apps.communication.models import ChatRoom
        ChatRoom.objects.filter(pk=self.room_id).update(last_message_at=timezone.now())

    @database_sync_to_async
    def mark_message_read(self, message_id):
        from apps.communication.models import ChatMessage
        try:
            message = ChatMessage.objects.get(pk=message_id)
            if self.is_agent:
                message.is_read_by_agent = True
            else:
                message.is_read_by_client = True
            message.save(update_fields=["is_read_by_agent", "is_read_by_client"])
        except ChatMessage.DoesNotExist:
            pass

    @database_sync_to_async
    def assign_agent_to_room(self, agent_id):
        from apps.communication.models import ChatRoom, ChatAgent
        try:
            room = ChatRoom.objects.get(pk=self.room_id)
            agent = ChatAgent.objects.get(pk=agent_id)
            if room.status == "waiting" and agent.can_accept_chat:
                room.assign_agent(agent)
                return True
        except (ChatRoom.DoesNotExist, ChatAgent.DoesNotExist):
            pass
        return False

    @database_sync_to_async
    def transfer_room(self, new_agent_id, reason):
        from apps.communication.models import ChatRoom, ChatAgent, ChatMessage
        try:
            room = ChatRoom.objects.get(pk=self.room_id)
            new_agent = ChatAgent.objects.get(pk=new_agent_id)
            if new_agent.can_accept_chat:
                old_agent_name = room.agent.user.get_full_name() if room.agent else "Unknown"
                room.agent = new_agent
                room.status = "transferred"
                room.save(update_fields=["agent", "status", "last_message_at"])

                # Add system message
                ChatMessage.objects.create(
                    room=room,
                    message_type="system",
                    content=f"Chat transferred from {old_agent_name} to {new_agent.user.get_full_name()}. Reason: {reason}",
                    is_from_client=False,
                )
                return True
        except (ChatRoom.DoesNotExist, ChatAgent.DoesNotExist):
            pass
        return False

    @database_sync_to_async
    def close_room(self, rating, feedback):
        from apps.communication.models import ChatRoom
        try:
            room = ChatRoom.objects.get(pk=self.room_id)
            room.status = "closed"
            room.closed_at = timezone.now()
            if rating:
                room.rating = rating
            if feedback:
                room.feedback = feedback
            room.save(update_fields=["status", "closed_at", "rating", "feedback"])
        except ChatRoom.DoesNotExist:
            pass

    @database_sync_to_async
    def notify_available_agents(self, message):
        from apps.communication.models import ChatAgent
        available_agents = ChatAgent.objects.filter(
            is_available=True,
            max_concurrent_chats__gt=models.F("assigned_rooms__count")
        ).distinct()

        for agent in available_agents:
            # Send notification to agent's personal channel
            pass  # Would need agent-specific channel

    @database_sync_to_async
    def get_agent_name(self, agent_id):
        from apps.communication.models import ChatAgent
        try:
            agent = ChatAgent.objects.get(pk=agent_id)
            return agent.user.get_full_name()
        except ChatAgent.DoesNotExist:
            return "Unknown Agent"

    @database_sync_to_async
    def send_room_state(self):
        from apps.communication.models import ChatRoom
        try:
            room = ChatRoom.objects.select_related("agent__user", "department").get(pk=self.room_id)
            state = {
                "type": "room_state",
                "room": {
                    "id": room.id,
                    "status": room.status,
                    "priority": room.priority,
                    "subject": room.subject,
                    "client_name": room.client_name,
                    "client_email": room.client_email,
                    "client_phone": room.client_phone,
                    "page_url": room.page_url,
                    "agent": {
                        "id": room.agent.id,
                        "name": room.agent.user.get_full_name(),
                    } if room.agent else None,
                    "department": room.department.name if room.department else None,
                    "created_at": room.created_at.isoformat(),
                    "wait_time_seconds": int(room.wait_time.total_seconds()),
                }
            }
            self.send(text_data=json.dumps(state))
        except ChatRoom.DoesNotExist:
            pass

    @database_sync_to_async
    def send_chat_history(self, before_id=None):
        from apps.communication.models import ChatMessage
        queryset = ChatMessage.objects.filter(room_id=self.room_id).select_related("sender")
        if before_id:
            queryset = queryset.filter(id__lt=before_id)
        messages = list(queryset.order_by("-created_at")[:50])
        messages.reverse()

        serialized = []
        for msg in messages:
            serialized.append({
                "id": msg.id,
                "sender_id": msg.sender_id,
                "sender_name": msg.sender.get_full_name() if msg.sender else msg.client_name,
                "is_from_client": msg.is_from_client,
                "message_type": msg.message_type,
                "content": msg.content,
                "file_url": msg.file.url if msg.file else None,
                "file_name": msg.file_name,
                "file_size": msg.file_size,
                "created_at": msg.created_at.isoformat(),
                "is_read_by_agent": msg.is_read_by_agent,
                "is_read_by_client": msg.is_read_by_client,
            })

        self.send(text_data=json.dumps({
            "type": "chat_history",
            "messages": serialized,
        }))

    def get_user_display_name(self):
        if self.user.is_authenticated:
            return self.user.get_full_name() or self.user.username
        return "Visitor"

    # Handlers for group messages
    async def chat_message(self, event):
        await self.send(text_data=json.dumps(event))

    async def user_joined(self, event):
        await self.send(text_data=json.dumps(event))

    async def user_left(self, event):
        await self.send(text_data=json.dumps(event))

    async def user_typing(self, event):
        await self.send(text_data=json.dumps(event))

    async def message_read(self, event):
        await self.send(text_data=json.dumps(event))

    async def agent_assigned(self, event):
        await self.send(text_data=json.dumps(event))

    async def room_transferred(self, event):
        await self.send(text_data=json.dumps(event))

    async def room_closed(self, event):
        await self.send(text_data=json.dumps(event))

    async def room_state(self, event):
        await self.send(text_data=json.dumps(event))

    async def chat_history(self, event):
        await self.send(text_data=json.dumps(event))