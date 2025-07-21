import json
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.contrib.gis.geos import Point
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync


# Import your DriverProfile and Order models here for type hinting/clarity,
# but ensure actual imports in sync_to_async functions to avoid circular dependencies
# if models depend on consumers during app startup.
# from users.models import DriverProfile
# from orders.models import Order, OrderStatus, DriverOrderAssignment

class DriverConsumer(AsyncWebsocketConsumer):
    user = None
    driver_id = None
    driver_group_name = None
    driver_profile = None

    async def connect(self):
        print('Connecting driver consumer...')
        if not self.scope["user"].is_authenticated:
            print("WebSocket connection refused: User not authenticated.")
            await self.close(code=1008)
            return

        self.user = self.scope["user"]
        self.driver_id = self.user.id

        try:
            self.driver_profile = await self._get_driver_profile(self.user)
            if not self.driver_profile:
                print(f"WebSocket connection refused: Driver profile not found for user ID {self.user.id}. Closing connection.")
                await self.close(code=1008)
                return
        except Exception as e:
            print(f"Error retrieving driver profile for user {self.user.id}: {e}")
            await self.close(code=1011)
            return

        self.driver_group_name = f'driver_{self.driver_id}'

        await self.channel_layer.group_add(
            self.driver_group_name,
            self.channel_name
        )

        await self.accept()

        connected_username = await sync_to_async(lambda: self.driver_profile.user.username)()
        connected_user_id = await sync_to_async(lambda: self.driver_profile.user.id)()

        print(f"WebSocket connected for driver: {connected_username} (Profile ID: {connected_user_id})")

        await self._update_driver_status_on_db(is_online=True)
        await self.send(text_data=json.dumps({"type": "status_confirmation", "message": "You are online!"}))


    async def disconnect(self, close_code):
        if self.user and self.user.is_authenticated and self.driver_profile:
            disconnected_username = await sync_to_async(lambda: self.user.username)()
            disconnected_profile_id = await sync_to_async(lambda: self.user.id)()

            print(f"WebSocket disconnected for driver: {disconnected_username} (Profile ID: {disconnected_profile_id}) with code: {close_code}")


            if self.driver_group_name:
                await self.channel_layer.group_discard(
                    self.driver_group_name,
                    self.channel_name
                )
            await self._update_driver_status_on_db(is_online=False)
        else:
            print(f"WebSocket disconnected with code: {close_code} (User not authenticated or profile not set)")


    async def receive(self, text_data):
        if not self.user or not self.user.is_authenticated or not self.driver_profile:
            print("Received message from unauthenticated/unprofiled connection. Closing.")
            await self.close(code=1008)
            return
        # print("Received message from driver consumer. Data:", text_data)
        data = json.loads(text_data)
        print(f"Driver {self.user.username} received data: {data}")
        message_type = data.get('type')
        order_id = data.get('order_id') # Many messages will include an order_id

        receiver_username = await sync_to_async(lambda: self.user.username)()
        receiver_profile_id = await sync_to_async(lambda: self.user.id)()

        print(f"Received message of type '{message_type}' from driver {receiver_username} (Profile ID: {receiver_profile_id})")

        if message_type == 'location_update':
            latitude = data.get('latitude')
            longitude = data.get('longitude')
            if latitude is not None and longitude is not None:
                await self._save_driver_location(latitude, longitude)
            else:
                print("Invalid location update: latitude or longitude missing.")
        elif message_type == 'order_accepted':
            if order_id:
                await self._handle_order_acceptance(order_id)
            else:
                print("Order acceptance message missing order_id.")
        elif message_type == 'order_denied':
            if order_id:
                await self._handle_order_denial(order_id, data.get('reason'))
            else:
                print("Order denial message missing order_id.")
        elif message_type == 'get_current_order_status':
            # send the current status of the order to the driver along with order details
            await self._handle_get_order_status_request()
        elif message_type == 'order_picked_up_confirmation':
            if order_id:
                await self._handle_order_picked_up_confirmation(order_id)
            else:
                print("Order picked up confirmation missing order_id.")
        elif message_type == 'order_delivered_confirmation':
            code = data.get('completion_code')
            if order_id and code:
                await self._handle_order_delivered_confirmation(order_id, code)
            else:
                print("Order delivered confirmation missing order_id.")
        else:
            print(f"Unknown message type received: {message_type}")


    # --- Helper Methods (already wrapped with @sync_to_async, but let's be careful about accesses inside them) ---

    @sync_to_async
    def _get_driver_profile(self, user_instance):
        from users.models import DriverProfile
        try:
            return DriverProfile.objects.select_related('user').get(user=user_instance)
        except DriverProfile.DoesNotExist:
            print(f"Driver profile does not exist for user {user_instance.username} (ID: {user_instance.id})")
            return None

    @sync_to_async
    def _save_driver_location(self, latitude, longitude):
        if not self.driver_profile: return

        from .models import DriverLocation # Assuming DriverLocation is in users app
        from users.models import DriverProfile
        
        # Refresh driver profile for location updates
        fresh_profile = DriverProfile.objects.select_related('user').get(user=self.user)
        self.driver_profile = fresh_profile
        
        DriverLocation.objects.create(
            driver=self.driver_profile,
              # Assuming no specific order is associated here
            location=Point(float(longitude), float(latitude), srid=4326),
        )
        self.driver_profile.last_active = timezone.now()
        # self.driver_profile.is_available = True 
        self.driver_profile.save(update_fields=['last_active'])

    @sync_to_async
    def _get_fresh_driver_profile(self):
        """Get fresh driver profile from database"""
        from users.models import DriverProfile
        try:
            return DriverProfile.objects.select_related('user').get(user=self.user)
        except DriverProfile.DoesNotExist:
            return None

    @sync_to_async
    def _update_driver_status_on_db(self, is_online):
        if not self.driver_profile: return
        from users.models import DriverProfile
        
        # Get fresh data from database to avoid stale state
        fresh_profile = DriverProfile.objects.select_related('user').get(user=self.user)
        self.driver_profile = fresh_profile  # Update cached version
        
        self.driver_profile.is_available = is_online
        # if the driver is not online, set state to offline unless they are in a specific state
        # like en_route_pickup or en_route_delivery
        if not is_online:
            if self.driver_profile.driver_state not in [DriverProfile.DriverState.ON_ORDER_ASSIGNMENT,
                                                        DriverProfile.DriverState.EN_ROUTE_PICKUP,
                                                        DriverProfile.DriverState.EN_ROUTE_CUSTOMER]:
                self.driver_profile.driver_state = DriverProfile.DriverState.OFFLINE

        else:
            # If the driver is coming online, set state to available unless they are already in a specific state
            # like en_route_pickup or en_route_delivery
            if self.driver_profile.driver_state not in [DriverProfile.DriverState.ON_ORDER_ASSIGNMENT,
                                                         DriverProfile.DriverState.EN_ROUTE_PICKUP,
                                                         DriverProfile.DriverState.EN_ROUTE_CUSTOMER]:
                self.driver_profile.driver_state = DriverProfile.DriverState.AVAILABLE
        
        self.driver_profile.last_active = timezone.now()
        self.driver_profile.save(update_fields=['driver_state','is_available', 'last_active'])
        username_for_log = self.driver_profile.user.username if self.driver_profile.user else "N/A"
        print(f"Driver {username_for_log} status updated to {is_online}, state: {self.driver_profile.driver_state}")

    @sync_to_async
    def _update_driver_last_active(self):
        if not self.driver_profile: return

        self.driver_profile.last_active = timezone.now()
        self.driver_profile.save(update_fields=['last_active'])

    # --- New Order Management Helper Methods ---
    # this method helps keep track of driver assignments
    @sync_to_async
    def _handle_order_assignment_send(self, order_id):
        from orders.models import Order, DriverOrderAssignment
        try:
            # order = Order.objects.get(id=order_id)

            DriverOrderAssignment.objects.create(
                driver=self.driver_profile,
                order_id=order_id,
                # status='pending' default
            )
            print(f"ORDER {order_id} sent to {self.driver_profile.user.username} - {self.driver_profile.user.phone_number}")
        except Exception as e:
            print(f"Error sending assignment request for order {order_id} to driver {self.driver_profile.user.username}")

    @sync_to_async
    def _handle_order_acceptance(self, order_id):
        from orders.models import Order, DriverOrderAssignment # Import models here
        from users.models import DriverProfile
        try:
            # Refresh driver profile to get latest state
            fresh_profile = DriverProfile.objects.select_related('user').get(user=self.user)
            self.driver_profile = fresh_profile
            
            order = Order.objects.get(id=order_id)
            # Ensure the order is in a state where it can be accepted (e.g., 'PENDING_DRIVER_ASSIGNMENT')
            if order.status in ['accepted']:

                order.status = 'assigned' # Or a similar status
                order.driver = self.driver_profile
                order.assigned_at = timezone.now()
                order.save(update_fields=['status', 'driver', 'assigned_at'])
                
                # update driver assigned table
                assignment = DriverOrderAssignment.objects.get(
                    order=order,
                    driver=self.driver_profile,
                )
                assignment.status = 'accepted'
                assignment.decision_at = timezone.now()
                assignment.save(update_fields=['status','decision_at'])

                # update driver profile
                self.driver_profile.driver_state = 'on_order_assignment'
                self.driver_profile.is_available = False
                self.driver_profile.save(update_fields=['driver_state', 'is_available'])
                
            else:
                raise Exception(f'Order status was in {order.status}, this cannot be correct')

            print(f"Order {order_id} accepted by driver {self.driver_profile.user.username}.")
            # Notify the restaurant/business or admin that the order has been accepted
            # This would likely involve sending a message to a different channel group (e.g., 'restaurant_group_X')
            return True
        except Order.DoesNotExist:
            print(f"Order {order_id} not found for acceptance by driver {self.driver_profile.user.username}.")
            return False
        except DriverOrderAssignment.DoesNotExist:
            print(f"No pending assignment for order {order_id} and driver {self.driver_profile.user.username}.")
            return False
        except Exception as e:
            print(f"Error accepting order {order_id} for driver {self.driver_profile.user.username}: {e}")
            return False

    @sync_to_async
    def _handle_order_denial(self, order_id, reason=None):
        from orders.models import DriverOrderAssignment
        from orders.services import assign_order_to_driver_service
        from users.models import DriverProfile
        try:
            # Refresh driver profile to get latest state
            fresh_profile = DriverProfile.objects.select_related('user').get(user=self.user)
            self.driver_profile = fresh_profile
            
            assignment = DriverOrderAssignment.objects.get(
                driver=self.driver_profile,
                order_id=order_id
            )
            assignment.status = 'rejected'
            assignment.decision_at = timezone.now()
            assignment.save(update_fields=['status','decision_at'])
            # assign another driver
            assign_order_to_driver_service(order_id)
            
        except Exception as e:
            print(f"Error denying order {order_id} for driver {self.driver_profile.user.username}: {e}")
            return False
        
    @sync_to_async
    def _handle_get_order_status_request(self):
        from orders.models import Order
        from users.models import DriverProfile
        try:
            # Refresh driver profile to get latest state
            fresh_profile = DriverProfile.objects.select_related('user').get(user=self.user)
            self.driver_profile = fresh_profile
            
            # get latest order assigned to this driver
            order = Order.objects.filter(driver=self.driver_profile).order_by('-created_at').first()
            if not order:
                print(f"No current order found for driver {self.driver_profile.user.username} with ID {self.driver_profile.user.id}.")
                return False
            # send the current status of the order to the driver along with order details
            async_to_sync(self.send)(text_data=json.dumps({
                "type": "current_order_status",
                "status": order.status,
                "order_details": {
                    "order_id": order.id,
                    "restaurant_name": order.restaurant.name if order.restaurant else 'N/A',
                    "pickup_address": order.restaurant.restaurant_address.street_address if order.restaurant and order.restaurant.restaurant_address else 'N/A',
                    "delivery_address": order.delivery_address.street_address if order.delivery_address else 'N/A',
                    "delivery_fee": str(order.delivery_fee),
                    "customer_name": order.customer.user.get_full_name() or order.customer.user.username,
                }
            }))
            print(f"Order status for {order.id} sent to driver {self.driver_profile.user.username}.")
            return True
        except Order.DoesNotExist:
            print(f"No current order found for driver {self.driver_profile.user.username} with ID {self.driver_profile.user.id}.")
            return False
        except Exception as e:
            print(f"Error retrieving order status for driver {self.driver_profile.user.username}: {e}")
            return False

    @sync_to_async
    def _handle_order_picked_up_confirmation(self, order_id):
        from orders.models import Order # Import models here
        from users.models import DriverProfile
        try:
            # Refresh driver profile to get latest state
            fresh_profile = DriverProfile.objects.select_related('user').get(user=self.user)
            self.driver_profile = fresh_profile
            
            order = Order.objects.get(id=order_id, driver=self.driver_profile)
            order.status = 'on_the_way'  # Set status to picked up
            order.picked_up_at = timezone.now()
            order.save(update_fields=['status', 'picked_up_at'])
            print(f"Order {order_id} picked up confirmed by driver {self.driver_profile.user.username}.")
            return True
        except Order.DoesNotExist:
            print(f"Order {order_id} not found or not assigned to driver {self.driver_profile.user.username} for pick up confirmation.")
            return False
        except Exception as e:
            print(f"Error confirming pick up for order {order_id} by driver {self.driver_profile.user.username}: {e}")
            return False

    @sync_to_async
    def _handle_order_delivered_confirmation(self, order_id, code):
        from orders.models import Order # Import models here
        from users.models import DriverProfile
        try:
            # Refresh driver profile to get latest state
            fresh_profile = DriverProfile.objects.select_related('user').get(user=self.user)
            self.driver_profile = fresh_profile
            
            order = Order.objects.get(id=order_id, driver=self.driver_profile)
            if order.delivery_confirm_code != code:
                print(f"Invalid delivery confirmation code {code} for order {order_id} by driver {self.driver_profile.user.username}.")
                # notify the driver that the code is incorrect
                async_to_sync(self.send)(text_data=json.dumps({
                    "type": "delivery_confirm_response",
                    "order_id": order_id,
                    "response": "rejected",
                }))
                return False
            else:
                order.status = 'delivered' # Set status to delivered
                order.delivered_at = timezone.now()
                order.save(update_fields=['status', 'delivered_at'])
                print(f"Order {order_id} delivered confirmed by driver {self.driver_profile.user.username}.")
                # Notify the driver that the delivery was successful
                async_to_sync(self.send)(text_data=json.dumps({
                    "type": "delivery_confirm_response",
                    "order_id": order_id,
                    "response": "accepted",
                }))
            
            return True
        except Order.DoesNotExist:
            print(f"Order {order_id} not found or not assigned to driver {self.driver_profile.user.username} for delivery confirmation.")
            return False
        except Exception as e:
            print(f"Error confirming delivery for order {order_id} by driver {self.driver_profile.user.username}: {e}")
            return False

    # --- Server-to-client methods (existing and new) ---

    async def new_order_assigned(self, event):
        order_details = event['order_details']
        await self.send(text_data=json.dumps({
            "type": "new_order_assigned",
            "order_details": order_details
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed new order {order_details.get('id')} to driver {username_for_log}")

    async def order_status_update(self, event):
        status = event.get('status', 'unknown')
        message = event.get('message', 'No additional information provided.')
        order_id = event.get('order_id', 'unknown')
        await self.send(text_data=json.dumps({
            "type": "order_status_update",
            "order_id": order_id,
            "status": status,
            "message": message
        }))
        # username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed order status update for order {order_id} to driver {event.get('driver_id','unknown')} with status '{status}'")

    async def current_order_status(self, event):
        order_id = event.get('order_id')
        status = event.get('status', 'unknown')
        order_details = event.get('details', {})
        await self.send(text_data=json.dumps({
            "type": "current_order_status",
            "order_id": order_id,
            "status": status,
            "order_details": order_details
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed order status response for order {order_id} to driver {username_for_log} with status '{status}'")

    async def driver_force_offline(self, event):
        reason = event.get('reason', 'Inactive for too long.')
        await self.send(text_data=json.dumps({
            "type": "driver_force_offline",
            "reason": reason
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed force offline command to driver {username_for_log}")

    async def order_ready_for_pickup(self, event):
        order_details = event['order_details']
        await self.send(text_data=json.dumps({
            "type": "order_ready_for_pickup",
            "order_details": order_details,
            "message": "Your assigned order is now ready for pickup at the restaurant!"
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed 'order ready for pickup' notification for order {order_details.get('order_id')} to driver {username_for_log}")

    async def order_delivery_update(self, event):
        order_details = event['order_details']
        message = event.get('message', 'Delivery instructions updated.')
        await self.send(text_data=json.dumps({
            "type": "order_delivery_update",
            "order_details": order_details,
            "message": message
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed delivery update for order {order_details.get('id')} to driver {username_for_log}")
    
    async def order_assign_request(self, event):
        order_details = event['order_details']
        message= event.get('message')
        await self.send(text_data=json.dumps({
            "type": "order_assign_request",
            "order_details": order_details,
            "message": message
        }))
    
    async def delivery_confirm_response(self, event):
        order_id = event.get('order_id')
        response = event.get('response', 'accepted')
        await self.send(text_data=json.dumps({
            "type": "order_confirm_response",
            "order_id": order_id,
            "response": response
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed order confirmation response for order {order_id} to driver {username_for_log} with response '{response}'")