import json
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async

class BaseAsyncConsumer(AsyncWebsocketConsumer):
    """
    Base class for all WebSocket consumers.
    Provides utility methods for standard message formats (ACK_SUCCESS, ACK_ERROR, etc.)
    and enforces authentication checks.
    """
    user = None
    group_name = None

    async def connect(self):
        """Standard connection logic with authentication check."""
        if not self.scope["user"].is_authenticated:
            await self.handle_unauthenticated()
            return False
        
        self.user = self.scope["user"]
        return True

    async def handle_unauthenticated(self):
        """Default behavior for unauthenticated connections."""
        print(f"WEBSOCKET ERROR: Connection refused for unauthenticated user.")
        await self.close(code=1008)

    async def receive(self, text_data):
        """
        Base receive method that parses JSON and uses a dispatcher.
        Subclasses should define a `message_handlers` dictionary.
        """
        if not self.user or not self.user.is_authenticated:
            await self.handle_unauthenticated()
            return

        try:
            data = json.loads(text_data)
            message_type = data.get('messageType')
            payload = data.get('payload', {})
            request_id = data.get('requestId')

            # Dispatch to the appropriate handler
            handler = self.get_handler(message_type)
            if handler:
                await handler(payload, request_id)
            else:
                await self.handle_unknown_message(message_type, request_id)

        except json.JSONDecodeError:
            await self.handle_invalid_json()
        except Exception as e:
            await self.handle_exception(e)

    def get_handler(self, message_type):
        """Return the handler method for a given message type."""
        handlers = getattr(self, 'message_handlers', {})
        return handlers.get(message_type)

    async def handle_unknown_message(self, message_type, request_id):
        print(f"WEBSOCKET ERROR: Unknown message type: {message_type}")
        if request_id:
            await self.send_ack_error(request_id, f"Unknown message type: {message_type}")

    async def handle_invalid_json(self):
        print("WEBSOCKET ERROR: Invalid JSON received")

    async def handle_exception(self, e):
        print(f"WEBSOCKET ERROR: Exception in consumer: {e}")

    # ==================== HELPER METHODS ====================

    async def send_json(self, message_type, payload=None):
        """Standardized JSON response format."""
        content = {"messageType": message_type}
        if payload is not None:
            content["payload"] = payload
        await self.send(text_data=json.dumps(content))

    async def send_ack_success(self, request_id, message="Success"):
        """Send successful acknowledgment."""
        if request_id:
            await self.send_json("ACK_SUCCESS", {
                "originalRequestId": request_id,
                "message": message
            })

    async def send_ack_error(self, request_id, error_message):
        """Send error acknowledgment."""
        if request_id:
            await self.send_json("ACK_ERROR", {
                "originalRequestId": request_id,
                "error": error_message
            })

    async def send_status_update(self, status, **extra_payload):
        """Send status update to the client."""
        payload = {"status": status}
        payload.update(extra_payload)
        await self.send_json("STATUS_UPDATE", payload)
