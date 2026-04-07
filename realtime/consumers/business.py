import json
from .base import BaseAsyncConsumer
from locations.services import (
    get_business_staff_profile_service,
    validate_business_staff_service
)
from asgiref.sync import sync_to_async
from django.utils import timezone

class BusinessConsumer(BaseAsyncConsumer):
    """
    Consumer for business-specific WebSocket interactions.
    Handles new order alerts and status updates for a specific business.
    """
    staff_profile = None
    business_id = None

    @property
    def message_handlers(self):
        return {
            # Business-specific handlers can be added here (e.g., set business status)
        }

    async def connect(self):
        self.business_id = self.scope['url_route']['kwargs'].get('business_id')
        print(f'WEBSOCKET DEBUG: Connecting business consumer (User: {self.user.id}, Business: {self.business_id})...')
        
        if await super().connect():
            self.staff_profile = await get_business_staff_profile_service(self.user)
            if not self.staff_profile:
                print(f"WEBSOCKET ERROR: Staff profile not found for user {self.user.id}.")
                await self.close(code=1008)
                return

            # Validate staff belongs to this business
            if not await validate_business_staff_service(self.user, self.business_id):
                print(f"WEBSOCKET ERROR: User {self.user.id} does not belong to business {self.business_id}.")
                await self.close(code=1008)
                return

            self.group_name = f'business_{self.business_id}'
            await self.channel_layer.group_add(self.group_name, self.channel_name)
            await self.accept()
            
            print(f"WEBSOCKET DEBUG: Staff {self.user.username} connected for business {self.business_id}.")

    async def disconnect(self, close_code):
        if self.group_name:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
        await super().disconnect(close_code)

    # ==================== CHANNEL LAYER HANDLERS ====================

    async def order_update(self, event):
        """
        Generic handler for order status updates broadcasted via handle_order_status_change.
        """
        await self.send_json("ORDER_STATUS_UPDATE", event['payload'])

    async def driver_accepted_order(self, event):
        """
        Handler for driver assignment broadcast.
        """
        await self.send_json("DRIVER_ACCEPTED_ORDER", event['payload'])

    async def new_order_alert(self, event):
        """
        Notify staff of a new incoming order.
        """
        await self.send_json("NEW_ORDER_ALERT", event['payload'])
