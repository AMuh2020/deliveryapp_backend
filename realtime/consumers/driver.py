import json
from .base import BaseAsyncConsumer
from locations.services import (
    get_driver_profile_service,
    get_driver_state_service,
    update_driver_location_service,
    update_driver_status_service,
    get_customer_tracking_driver_service,
    validate_delivery_code_service,
    get_order_details_service
)
from users.models import DriverProfile
from orders.models import Order
from orders.services import handle_order_status_change
from asgiref.sync import sync_to_async
from django.utils import timezone
from orders.models import DriverOrderAssignment

class DriverConsumer(BaseAsyncConsumer):
    """
    Consumer for driver-specific WebSocket interactions.
    Handles location updates, order state transitions, and status updates.
    """
    driver_profile = None

    @property
    def message_handlers(self):
        return {
            'DRIVER_LOCATION_UPDATE': self._handle_location_update,
            'DRIVER_ACCEPT_ORDER': self._handle_order_acceptance,
            'DRIVER_REJECT_ORDER': self._handle_order_rejection,
            'DRIVER_ORDER_PICKUP': self._handle_order_pickup,
            'DRIVER_DELIVERY_COMPLETE': self._handle_delivery_complete,
            'DRIVER_STATUS_UPDATE': self._handle_status_update,
        }

    async def connect(self):
        print('WEBSOCKET DEBUG: Connecting driver consumer...')
        if await super().connect():
            self.driver_profile = await get_driver_profile_service(self.user)
            if not self.driver_profile:
                print(f"WEBSOCKET ERROR: Driver profile not found for user {self.user.id}.")
                await self.close(code=1008)
                return

            self.group_name = f'driver_{self.user.id}'
            await self.channel_layer.group_add(self.group_name, self.channel_name)
            await self.accept()

            # Phase 1: Initial Connection & Status Check
            await self._handle_initial_connection()
            print(f"WEBSOCKET DEBUG: Driver {self.user.username} connected.")

    async def disconnect(self, close_code):
        if self.user and self.user.is_authenticated and self.driver_profile:
            print(f"WEBSOCKET DEBUG: Disconnecting driver {self.user.username} (code: {close_code})")
            if self.group_name:
                await self.channel_layer.group_discard(self.group_name, self.channel_name)
            
            # Update status to offline if not mid-delivery
            if self.driver_profile.driver_status != DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT:
                await update_driver_status_service(self.user, DriverProfile.DriverStatus.OFFLINE)
        await super().disconnect(close_code)

    # ==================== INITIAL CONNECTION ====================

    async def _handle_initial_connection(self):
        """Phase 1: Check driver's last known state and restore or set to available."""
        state = await get_driver_state_service(self.user)
        print("WEBSOCKET DEBUG: Driver state:", state)
        if state['status'] == DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT:
            order_details = await get_order_details_service(state['orderId'])
            print("WEBSOCKET DEBUG: Restoring driver status to ON_ORDER_ASSIGNMENT")
            await self.send_json("DRIVER_STATUS_RESTORE", {
                "status": state['status'],
                "phase": state.get('phase', DriverProfile.AssignmentPhase.ASSIGNED),
                "payload": order_details
            })
        else:
            await update_driver_status_service(self.user, DriverProfile.DriverStatus.AVAILABLE)
            await self.send_json("DRIVER_STATUS_UPDATE", {
                "driverId": str(self.user.id),
                "status": DriverProfile.DriverStatus.AVAILABLE
            })

    # ==================== MESSAGE HANDLERS ====================

    async def _handle_location_update(self, payload, request_id):
        latitude = payload.get('latitude')
        longitude = payload.get('longitude')
        
        if latitude is not None and longitude is not None:
            success = await update_driver_location_service(self.user, latitude, longitude)
            if success:
                # Update local profile ref
                # self.driver_profile.refresh_from_db() # sync_to_async this if needed
                # Broadcast to customer
                await self._broadcast_location_to_customers(latitude, longitude)
                print(f"WEBSOCKET DEBUG: Location updated for driver {self.user.username}")

    async def _handle_order_acceptance(self, payload, request_id):
        from orders.models import DriverOrderAssignment
        order_id = payload.get('orderId')
        if not order_id:
            await self.send_ack_error(request_id, "Missing orderId")
            return

        # Update assignment status
        try:
            assignment = await sync_to_async(DriverOrderAssignment.objects.get)(
                order_id=order_id, 
                driver=self.driver_profile, 
                status=DriverOrderAssignment.DriverOrderStatus.PENDING
            )
            assignment.status = DriverOrderAssignment.DriverOrderStatus.ACCEPTED
            assignment.decision_at = timezone.now()
            await sync_to_async(assignment.save)()
            
            # Broadcast the update (this triggers the notification to customer/business via service)
            # The signal on DriverOrderAssignment already updated the order.is_assigned and order.driver
            order = await sync_to_async(Order.objects.get)(id=order_id)
            await sync_to_async(handle_order_status_change)(order.id, order.status)

            await self.send_ack_success(request_id, "Order accepted")
            order_details = await get_order_details_service(order_id)
            await self.send_json("ORDER_ACCEPTED_DETAILS", order_details)
            await self.send_status_update(DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT, phase=DriverProfile.AssignmentPhase.ASSIGNED)
        except DriverOrderAssignment.DoesNotExist:
            await self.send_ack_error(request_id, "No pending assignment found for this order")
        except Exception as e:
            print(f"WEBSOCKET ERROR: Failed to accept order: {e}")
            await self.send_ack_error(request_id, "Failed to accept order")

    async def _handle_order_rejection(self, payload, request_id):
        order_id = payload.get('orderId')
        # set the driver order assignment to rejected
        try:
            assignment = await sync_to_async(DriverOrderAssignment.objects.get)(
                order_id=order_id, 
                driver=self.driver_profile, 
                status=DriverOrderAssignment.DriverOrderStatus.PENDING
            )
            assignment.status = DriverOrderAssignment.DriverOrderStatus.REJECTED
            assignment.decision_at = timezone.now()
            await sync_to_async(assignment.save)()
            
            # Broadcast the update (this triggers the notification to customer/business via service)
            # The signal on DriverOrderAssignment already updated the order.is_assigned and order.driver
            # order = await sync_to_async(Order.objects.get)(id=order_id)
            # await sync_to_async(handle_order_status_change)(order.id, order.status)

            # await self.send_ack_success(request_id, "Order rejected")
            # order_details = await get_order_details_service(order_id)
            # await self.send_json("ORDER_REJECTED_DETAILS", order_details)
            # await self.send_status_update(DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT, phase=DriverProfile.AssignmentPhase.ASSIGNED)
        except DriverOrderAssignment.DoesNotExist:
            await self.send_ack_error(request_id, "No pending assignment found for this order")
        except Exception as e:
            print(f"WEBSOCKET ERROR: Failed to reject order: {e}")
            await self.send_ack_error(request_id, "Failed to reject order")

    async def _handle_order_pickup(self, payload, request_id):
        order_id = payload.get('orderId')
        success = await sync_to_async(handle_order_status_change)(order_id, Order.Status.ON_THE_WAY)
        if success:
            await self.send_ack_success(request_id, "Pickup confirmed")
            await self.send_status_update(DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT, phase=DriverProfile.AssignmentPhase.EN_ROUTE_DELIVERY)
        else:
            await self.send_ack_error(request_id, "Failed to confirm pickup")

    async def _handle_delivery_complete(self, payload, request_id):
        order_id = payload.get('orderId')
        confirmation_code = payload.get('confirmationCode')
        
        valid_code = await validate_delivery_code_service(order_id, confirmation_code)
        if not valid_code:
            await self.send_ack_error(request_id, "Invalid confirmation code")
            return

        success = await sync_to_async(handle_order_status_change)(order_id, Order.Status.DELIVERED)
        if success:
            await self.send_ack_success(request_id, "Delivery completed")
            await self.send_status_update(DriverProfile.DriverStatus.AVAILABLE)
        else:
            await self.send_ack_error(request_id, "Delivery completion failed")

    async def _handle_status_update(self, payload, request_id):
        new_status = payload.get('status')
        valid_statuses = [DriverProfile.DriverStatus.AVAILABLE, DriverProfile.DriverStatus.OFFLINE]
        
        if new_status not in valid_statuses:
            await self.send_ack_error(request_id, f"Invalid status. Must be {valid_statuses}")
            return
            
        await update_driver_status_service(self.user, new_status)
        await self.send_ack_success(request_id, f"Status changed to {new_status}")
        await self.send_status_update(new_status)

    # ==================== HELPERS ====================

    async def _broadcast_location_to_customers(self, latitude, longitude):
        customer_id = await get_customer_tracking_driver_service(self.driver_profile)
        if customer_id:
            customer_group = f'customer_{customer_id}'
            await self.channel_layer.group_send(
                customer_group,
                {
                    'type': 'live_driver_location_update',
                    'payload': {
                        'driverId': str(self.user.id),
                        'latitude': str(latitude),
                        'longitude': str(longitude),
                        'timestamp': timezone.now().isoformat()
                    }
                }
            )

    # ==================== CHANNEL LAYER HANDLERS ====================

    async def order_assignment_request(self, event):
        await self.send_json("ORDER_ASSIGNMENT_REQUEST", event['payload'])

    async def order_ready_for_pickup(self, event):
        await self.send_json("ORDER_READY_FOR_PICKUP", event['payload'])

    async def driver_force_offline(self, event):
        await self.send_json("DRIVER_FORCE_OFFLINE", {"reason": event.get('reason', 'Administrative action')})
        await self.close()
