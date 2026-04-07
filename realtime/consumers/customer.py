import json
from .base import BaseAsyncConsumer
from locations.services import (
    get_customer_profile_service,
    validate_order_ownership_service,
    get_order_tracking_data_service
)
from asgiref.sync import sync_to_async
from django.utils import timezone

class CustomerConsumer(BaseAsyncConsumer):
    """
    Consumer for customer-specific WebSocket interactions.
    Handles order tracking and live driver updates for a specific order.
    """
    customer_profile = None
    order_id = None

    @property
    def message_handlers(self):
        return {
            'REQUEST_ORDER_STATUS': self._handle_order_status_request,
            'REQUEST_DRIVER_LOCATION': self._handle_driver_location_request,
            'SUBSCRIBE_ORDER': self._handle_order_subscription,
        }

    async def connect(self):
        self.order_id = self.scope['url_route']['kwargs'].get('order_id')
        print(f'WEBSOCKET DEBUG: Connecting customer consumer (User: {self.user}, Order: {self.order_id})...')
        
        if await super().connect():
            self.customer_profile = await get_customer_profile_service(self.user)
            if not self.customer_profile:
                print(f"WEBSOCKET ERROR: Customer profile not found for user {self.user}.")
                await self.close(code=1008)
                return

            # Validate order ownership if order_id is provided in URL
            if self.order_id and not await validate_order_ownership_service(self.user, self.order_id):
                print(f"WEBSOCKET ERROR: User {self.user.id} does not own order {self.order_id}.")
                await self.close(code=1008)
                return

            # Group 1: General Customer Group (Always connected)
            self.group_name = f'customer_{self.user.id}'
            await self.channel_layer.group_add(self.group_name, self.channel_name)

            # Group 2: Specific Order Group (Optional, for tracking)
            if self.order_id:
                await self.channel_layer.group_add(f'order_{self.order_id}', self.channel_name)

            await self.accept()

            # Phase 1: Send initial tracking data if connected to an order
            if self.order_id:
                await self._handle_initial_connection()
            
            print(f"WEBSOCKET DEBUG: Customer {self.user.username} connected.")

    async def disconnect(self, close_code):
        if self.group_name:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
        if self.order_id:
            await self.channel_layer.group_discard(f'order_{self.order_id}', self.channel_name)
        await super().disconnect(close_code)


    async def _handle_initial_connection(self):
        """Send current order status and last known driver location on connection."""
        tracking_data = await get_order_tracking_data_service(self.order_id)
        if tracking_data:
            await self.send_json("LIVE_DRIVER_STATUS", tracking_data)

    # ==================== MESSAGE HANDLERS ====================

    async def _handle_order_status_request(self, payload, request_id):
        tracking_data = await get_order_tracking_data_service(self.order_id)
        if tracking_data:
            await self.send_ack_success(request_id)
            await self.send_json("ORDER_STATUS_RESPONSE", tracking_data)
        else:
            await self.send_ack_error(request_id, "Order tracking data unavailable")

    async def _handle_driver_location_request(self, payload, request_id):
        tracking_data = await get_order_tracking_data_service(self.order_id)
        if tracking_data and tracking_data.get("currentLocation"):
            await self.send_ack_success(request_id)
            await self.send_json("DRIVER_LOCATION_RESPONSE", {
                "orderId": self.order_id,
                "currentLocation": tracking_data["currentLocation"],
                "timestamp": timezone.now().isoformat()
            })
        else:
            await self.send_ack_error(request_id, "Driver location currently unavailable")

    async def _handle_order_subscription(self, payload, request_id):
        """Allows switching focus to a different order without reconnecting."""
        order_id = payload.get('orderId')
        if not order_id:
            await self.send_ack_error(request_id, "Missing orderId")
            return
            
        if await validate_order_ownership_service(self.user, order_id):
            # Leave old order group if exists
            if self.order_id:
                await self.channel_layer.group_discard(f'order_{self.order_id}', self.channel_name)
            
            self.order_id = order_id
            await self.channel_layer.group_add(f'order_{self.order_id}', self.channel_name)
            await self.send_ack_success(request_id, f"Subscribed to order {order_id}")
            await self._handle_initial_connection()
        else:
            await self.send_ack_error(request_id, "Unauthorized or order does not exist")

    # ==================== CHANNEL LAYER HANDLERS ====================

    async def order_update(self, event):
        """
        Generic handler for order status updates broadcasted via handle_order_status_change.
        """
        await self.send_json("ORDER_STATUS_UPDATE", event['payload'])

    async def driver_accepted_order(self, event):
        """
        Handler for driver assignment broadcast.
        Called when a driver accepts an assignment for this order.
        """
        await self.send_json("DRIVER_ACCEPTED_ORDER", event['payload'])

    async def live_driver_location_update(self, event):

        """
        Broadcasting handler for driver location updates.
        This is called via group_send from the DriverConsumer.
        """
        payload = event.get('payload', {})
        # We only send if it's the driver for THIS order (though group naming handles most of this)
        await self.send_json("LIVE_DRIVER_LOCATION_UPDATE", payload)
