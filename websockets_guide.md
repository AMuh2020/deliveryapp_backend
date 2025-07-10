Django Channels Driver Consumer Documentation
This document outlines the DriverConsumer in your Django Channels setup, focusing on its role in managing driver-specific WebSocket communication for order assignment, status updates, and location tracking.

Goal: Rapidly implement driver-facing WebSocket functionalities for an order delivery system.

1. Overview
The DriverConsumer handles real-time communication between your Django backend and connected driver applications. It manages:

Driver Connectivity: Establishing and maintaining WebSocket connections.

Availability Status: Updating driver online/offline status in the database.

Location Tracking: Receiving periodic location updates from drivers.

Order Assignment: Notifying drivers of new order assignments.

Order Lifecycle Management: Handling driver actions (accept/deny, pickup, delivery confirmation) and updating order statuses.

Notifications: Sending real-time updates to drivers (e.g., order ready for pickup).

2. Setup & Installation (Prerequisites)
Ensure you have Django Channels configured in your project.

2.1. asgi.py (Project Level)
Your project's asgi.py should route WebSocket connections to your consumer.

Python

# your_project/asgi.py

import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from django.urls import path
from users.consumers import DriverConsumer # Adjust this import path

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'your_project.settings')

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AuthMiddlewareStack(
        URLRouter([
            # Add your WebSocket URL patterns here
            path("ws/driver/", DriverConsumer.as_asgi()),
            # Add other consumers if you have them, e.g., path("ws/customer/", CustomerConsumer.as_asgi())
        ])
    ),
})
2.2. Models (users/models.py, orders/models.py)
You need DriverProfile and Order models, plus a DriverOrderAssignment model (highly recommended).

users/models.py (Example)

Python

from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()

class DriverProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='driver_profile')
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    is_available = models.BooleanField(default=False)
    last_active = models.DateTimeField(null=True, blank=True)
    # Add other driver-specific fields like vehicle details, etc.

    def __str__(self):
        return f"Driver Profile for {self.user.username}"

class DriverLocation(models.Model):
    driver = models.OneToOneField(DriverProfile, on_delete=models.CASCADE, related_name='current_location')
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.Decimal_Field(max_digits=9, decimal_places=6)
    timestamp = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Location for {self.driver.user.username}: ({self.latitude}, {self.longitude})"
orders/models.py (Example)

Python

from django.db import models
from django.conf import settings
from django.utils import timezone

# Assuming you have a DriverProfile in users app
# from users.models import DriverProfile (import within functions if needed for circular dependency)

class OrderStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    ASSIGNED = 'ASSIGNED', 'Assigned to Driver' # When system first assigns
    ACCEPTED_BY_DRIVER = 'ACCEPTED_BY_DRIVER', 'Accepted by Driver'
    DENIED_BY_DRIVER = 'DENIED_BY_DRIVER', 'Denied by Driver'
    PREPARING = 'PREPARING', 'Preparing' # Restaurant status
    READY_FOR_PICKUP = 'READY_FOR_PICKUP', 'Ready for Pickup' # Restaurant status
    PICKED_UP = 'PICKED_UP', 'Picked Up' # Driver confirms pickup
    EN_ROUTE = 'EN_ROUTE', 'En Route'
    DELIVERED = 'DELIVERED', 'Delivered'
    COMPLETED = 'COMPLETED', 'Completed'
    CANCELLED = 'CANCELLED', 'Cancelled'

class DriverAssignmentStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending Acceptance'
    ACCEPTED = 'ACCEPTED', 'Accepted'
    DENIED = 'DENIED', 'Denied'
    CANCELLED_BY_SYSTEM = 'CANCELLED_BY_SYSTEM', 'Cancelled By System'

class Order(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='customer_orders')
    restaurant = models.ForeignKey('restaurants.Restaurant', on_delete=models.CASCADE, related_name='restaurant_orders') # Example
    status = models.CharField(max_length=50, choices=OrderStatus.choices, default=OrderStatus.PENDING)
    assigned_driver = models.ForeignKey('users.DriverProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='current_assigned_orders')
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    picked_up_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    # ... other order details (e.g., total amount, items, pickup/delivery address)

    def __str__(self):
        return f"Order {self.id} - Status: {self.status}"

class DriverOrderAssignment(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='assignments')
    driver = models.ForeignKey('users.DriverProfile', on_delete=models.CASCADE, related_name='assigned_orders')
    status = models.CharField(max_length=50, choices=DriverAssignmentStatus.choices, default=DriverAssignmentStatus.PENDING)
    assigned_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    denied_at = models.DateTimeField(null=True, blank=True)
    denial_reason = models.TextField(null=True, blank=True)

    class Meta:
        # A driver should typically only have one *pending* assignment per order at a time
        unique_together = ('order', 'driver')

    def __str__(self):
        return f"Assignment for Order {self.order.id} to Driver {self.driver.user.username} - Status: {self.status}"

3. DriverConsumer Code (users/consumers.py)
This is the core of your driver WebSocket functionality.

Python

# users/consumers.py

import json
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()

class DriverConsumer(AsyncWebsocketConsumer):
    user = None
    driver_id = None
    driver_group_name = None
    driver_profile = None

    async def connect(self):
        """Handles new WebSocket connections."""
        if not self.scope["user"].is_authenticated:
            print("WebSocket connection refused: User not authenticated.")
            await self.close(code=1008) # Close code for policy violation / unauthenticated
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
            await self.close(code=1011) # Close code for internal error
            return

        # Define the unique group name for this driver
        self.driver_group_name = f'driver_{self.driver_id}'

        # Add the channel to the group
        await self.channel_layer.group_add(
            self.driver_group_name,
            self.channel_name
        )

        await self.accept() # Accept the WebSocket connection

        # Log and update driver status
        connected_username = await sync_to_async(lambda: self.driver_profile.user.username)()
        print(f"WebSocket connected for driver: {connected_username} (Profile ID: {self.driver_profile.id})")

        await self._update_driver_status_on_db(is_online=True)
        await self.send(text_data=json.dumps({"type": "status_confirmation", "message": "You are online!"}))


    async def disconnect(self, close_code):
        """Handles WebSocket disconnections."""
        if self.user and self.user.is_authenticated and self.driver_profile:
            disconnected_username = await sync_to_async(lambda: self.user.username)()
            print(f"WebSocket disconnected for driver: {disconnected_username} (Profile ID: {self.driver_profile.id}) with code: {close_code}")

            if self.driver_group_name:
                await self.channel_layer.group_discard(
                    self.driver_group_name,
                    self.channel_name
                )
            await self._update_driver_status_on_db(is_online=False)
        else:
            print(f"WebSocket disconnected with code: {close_code} (User not authenticated or profile not set)")


    async def receive(self, text_data):
        """Receives messages from the WebSocket."""
        if not self.user or not self.user.is_authenticated or not self.driver_profile:
            print("Received message from unauthenticated/unprofiled connection. Closing.")
            await self.close(code=1008)
            return

        data = json.loads(text_data)
        message_type = data.get('type')
        order_id = data.get('order_id')

        receiver_username = await sync_to_async(lambda: self.user.username)()
        print(f"Received message of type '{message_type}' from driver {receiver_username} (Profile ID: {self.driver_profile.id})")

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
        elif message_type == 'order_picked_up_confirmation':
            if order_id:
                await self._handle_order_picked_up_confirmation(order_id)
            else:
                print("Order picked up confirmation missing order_id.")
        elif message_type == 'order_delivered_confirmation':
            if order_id:
                await self._handle_order_delivered_confirmation(order_id)
            else:
                print("Order delivered confirmation missing order_id.")
        else:
            print(f"Unknown message type received: {message_type}")


    # --- Helper Methods (Database Interactions via sync_to_async) ---

    @sync_to_async
    def _get_driver_profile(self, user_instance):
        """Fetches the DriverProfile for the given user."""
        from users.models import DriverProfile # Import inside to avoid circular deps
        try:
            return DriverProfile.objects.select_related('user').get(user=user_instance)
        except DriverProfile.DoesNotExist:
            print(f"Driver profile does not exist for user {user_instance.username} (ID: {user_instance.id})")
            return None

    @sync_to_async
    def _save_driver_location(self, latitude, longitude):
        """Updates or creates the driver's current location."""
        if not self.driver_profile: return

        from users.models import DriverLocation # Import inside
        DriverLocation.objects.update_or_create(
            driver=self.driver_profile,
            defaults={
                'latitude': latitude,
                'longitude': longitude,
                'timestamp': timezone.now()
            }
        )
        self.driver_profile.last_active = timezone.now()
        self.driver_profile.save(update_fields=['last_active'])

    @sync_to_async
    def _update_driver_status_on_db(self, is_online):
        """Updates the driver's online/availability status."""
        if not self.driver_profile: return

        self.driver_profile.is_available = is_online
        self.driver_profile.last_active = timezone.now()
        self.driver_profile.save(update_fields=['is_available', 'last_active'])
        username_for_log = self.driver_profile.user.username if self.driver_profile.user else "N/A"
        print(f"Driver {username_for_log} status updated to {is_online}")

    @sync_to_async
    def _handle_order_acceptance(self, order_id):
        """Handles a driver accepting an assigned order."""
        from orders.models import Order, OrderStatus, DriverOrderAssignment # Import models here
        try:
            order = Order.objects.get(id=order_id)
            assignment = DriverOrderAssignment.objects.get(order=order, driver=self.driver_profile, status='PENDING')
            assignment.status = DriverOrderAssignment.ACCEPTED
            assignment.accepted_at = timezone.now()
            assignment.save()

            order.status = OrderStatus.ACCEPTED_BY_DRIVER
            order.assigned_driver = self.driver_profile
            order.save(update_fields=['status', 'assigned_driver'])

            print(f"Order {order_id} accepted by driver {self.driver_profile.user.username}.")
            # TODO: Add logic to notify restaurant/system that order is accepted
            return True
        except (Order.DoesNotExist, DriverOrderAssignment.DoesNotExist) as e:
            print(f"Acceptance failed for order {order_id} by driver {self.driver_profile.user.username}: {e}")
            return False
        except Exception as e:
            print(f"Error accepting order {order_id}: {e}")
            return False

    @sync_to_async
    def _handle_order_denial(self, order_id, reason=None):
        """Handles a driver denying an assigned order."""
        from orders.models import Order, OrderStatus, DriverOrderAssignment # Import models here
        try:
            order = Order.objects.get(id=order_id)
            assignment = DriverOrderAssignment.objects.get(order=order, driver=self.driver_profile, status='PENDING')
            assignment.status = DriverOrderAssignment.DENIED
            assignment.denied_at = timezone.now()
            assignment.denial_reason = reason
            assignment.save()

            # Logic to re-assign order or mark it as unassigned
            order.assigned_driver = None
            order.status = OrderStatus.PENDING # Or a specific re-assignment status
            order.save(update_fields=['status', 'assigned_driver'])

            print(f"Order {order_id} denied by driver {self.driver_profile.user.username}. Reason: {reason}")
            # TODO: Add logic to trigger re-assignment or alert admin
            return True
        except (Order.DoesNotExist, DriverOrderAssignment.DoesNotExist) as e:
            print(f"Denial failed for order {order_id} by driver {self.driver_profile.user.username}: {e}")
            return False
        except Exception as e:
            print(f"Error denying order {order_id}: {e}")
            return False

    @sync_to_async
    def _handle_order_picked_up_confirmation(self, order_id):
        """Handles driver confirmation of order pickup."""
        from orders.models import Order, OrderStatus # Import models here
        try:
            order = Order.objects.get(id=order_id, assigned_driver=self.driver_profile)
            order.status = OrderStatus.PICKED_UP
            order.picked_up_at = timezone.now()
            order.save(update_fields=['status', 'picked_up_at'])
            print(f"Order {order_id} picked up confirmed by driver {self.driver_profile.user.username}.")

            # TODO: Notify customer (via customer consumer/group), enable higher location update frequency
            return True
        except Order.DoesNotExist:
            print(f"Order {order_id} not found or not assigned to driver {self.driver_profile.user.username} for pick up confirmation.")
            return False
        except Exception as e:
            print(f"Error confirming pick up for order {order_id}: {e}")
            return False

    @sync_to_async
    def _handle_order_delivered_confirmation(self, order_id):
        """Handles driver confirmation of order delivery."""
        from orders.models import Order, OrderStatus # Import models here
        try:
            order = Order.objects.get(id=order_id, assigned_driver=self.driver_profile)
            order.status = OrderStatus.DELIVERED
            order.delivered_at = timezone.now()
            order.save(update_fields=['status', 'delivered_at'])
            print(f"Order {order_id} delivered confirmed by driver {self.driver_profile.user.username}.")

            # TODO: Notify customer (final confirmation), mark driver as available again
            # await self._update_driver_status_on_db(is_online=True)
            return True
        except Order.DoesNotExist:
            print(f"Order {order_id} not found or not assigned to driver {self.driver_profile.user.username} for delivery confirmation.")
            return False
        except Exception as e:
            print(f"Error confirming delivery for order {order_id}: {e}")
            return False

    # --- Server-to-client methods (called by channel_layer.group_send from backend) ---

    async def new_order_assigned(self, event):
        """Sends a new order assignment notification to the driver."""
        order_details = event['order_details']
        await self.send(text_data=json.dumps({
            "type": "new_order_assigned",
            "order_details": order_details
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed new order {order_details.get('id')} to driver {username_for_log}")

    async def order_ready_for_pickup(self, event):
        """Notifies the driver that an assigned order is ready for pickup."""
        order_details = event['order_details']
        await self.send(text_data=json.dumps({
            "type": "order_ready_for_pickup",
            "order_details": order_details,
            "message": "Your assigned order is now ready for pickup at the restaurant!"
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed 'order ready for pickup' notification for order {order_details.get('id')} to driver {username_for_log}")

    async def order_delivery_update(self, event):
        """Sends a general delivery update (e.g., new instructions) to the driver."""
        order_details = event['order_details']
        message = event.get('message', 'Delivery instructions updated.')
        await self.send(text_data=json.dumps({
            "type": "order_delivery_update",
            "order_details": order_details,
            "message": message
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed delivery update for order {order_details.get('id')} to driver {username_for_log}")

    async def driver_force_offline(self, event):
        """Commands the driver client to go offline (e.g., due to inactivity)."""
        reason = event.get('reason', 'Inactive for too long.')
        await self.send(text_data=json.dumps({
            "type": "driver_force_offline",
            "reason": reason
        }))
        username_for_log = await sync_to_async(lambda: self.driver_profile.user.username)() if self.driver_profile else "N/A"
        print(f"Pushed force offline command to driver {username_for_log}")

4. Message Types (Client-Server Communication)
This section details the JSON message formats expected by the consumer from the client, and sent by the consumer to the client.

4.1. Messages from Client (Driver App) to Server
These messages are sent by the driver's application to update status or confirm actions.

type

Description

order_id (Optional)

latitude, longitude (Optional)

reason (Optional)

location_update

Driver's current GPS location.

No

Yes (required)

No

order_accepted

Driver accepts an assigned order.

Yes

No

No

order_denied

Driver denies an assigned order.

Yes

No

Yes

order_picked_up_confirmation

Driver confirms picking up an order.

Yes

No

No

order_delivered_confirmation

Driver confirms order delivery.

Yes

No

No


Export to Sheets
Example location_update payload:

```JSON

{
    "type": "location_update",
    "latitude": 6.5244,
    "longitude": 3.3792
}
```
Example order_accepted payload:

```JSON

{
    "type": "order_accepted",
    "order_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef"
}
```
4.2. Messages from Server to Client (Driver App)
These messages are sent from your Django backend (via Channel Layer) to the driver's application.

type

Description

order_details (Object)

message (Optional)

reason (Optional)

status_confirmation

Confirms successful connection and online status.

No

Yes

No

new_order_assigned

Notifies driver of a new order to accept/deny.

Yes

No

No

order_ready_for_pickup

Notifies driver order is ready at restaurant.

Yes

Yes

No

order_delivery_update

General update about an ongoing delivery.

Yes

Yes

No

driver_force_offline

Commands client to go offline (e.g., inactivity).

No

No

Yes


Export to Sheets
Example new_order_assigned payload:

```JSON

{
    "type": "new_order_assigned",
    "order_details": {
        "id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
        "customer_name": "John Doe",
        "pickup_address": "123 Restaurant St, City",
        "delivery_address": "456 Customer Ave, City",
        "estimated_time": "30 mins",
        "total_amount": 15000,
        "items": [{"name": "Burger", "qty": 1}, {"name": "Fries", "qty": 1}]
    }
}
```
5. Backend Integration (Triggering Server-to-Client Messages)
To send messages to a specific driver, you'll use the Channels Layer from your Django views, management commands, or other services.

Example views.py or tasks.py:

```Python

# Assuming this is in a Django view, management command, or background task
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from users.models import DriverProfile
from orders.models import Order # Assuming you have these models

def dispatch_new_order(order_obj, driver_profile_obj):
    """
    Sends a new order assignment notification to a specific driver.
    Call this when you assign an order to a driver.
    """
    channel_layer = get_channel_layer()
    driver_group_name = f'driver_{driver_profile_obj.user.id}' # Group name matches consumer's 'driver_{self.driver_id}'

    # Prepare order details to send to the driver (only necessary info)
    order_details = {
        'id': str(order_obj.id), # Always send UUIDs as strings
        'customer_name': order_obj.customer.username,
        'pickup_address': 'Restaurant Address', # Replace with actual logic to get restaurant address
        'delivery_address': 'Customer Delivery Address', # Replace with actual logic to get customer address
        'estimated_time': '30 mins', # Dynamic calculation recommended
        # Add other relevant details
    }

    async_to_sync(channel_layer.group_send)(
        driver_group_name,
        {
            "type": "new_order_assigned", # This matches the consumer's method name
            "order_details": order_details
        }
    )
    print(f"New order {order_obj.id} pushed to driver {driver_profile_obj.user.username}")

def notify_order_ready(order_obj):
    """
    Notifies the assigned driver that the order is ready for pickup.
    Call this when the restaurant confirms the order is prepared.
    """
    if not order_obj.assigned_driver:
        print(f"Order {order_obj.id} has no assigned driver to notify.")
        return

    channel_layer = get_channel_layer()
    driver_group_name = f'driver_{order_obj.assigned_driver.user.id}'

    order_details = {
        'id': str(order_obj.id),
        'restaurant_name': order_obj.restaurant.name, # Example
        'restaurant_address': 'Restaurant Address', # Replace with actual logic
    }

    async_to_sync(channel_layer.group_send)(
        driver_group_name,
        {
            "type": "order_ready_for_pickup",
            "order_details": order_details,
            "message": "Your assigned order is now ready for pickup at the restaurant!"
        }
    )
    print(f"Order {order_obj.id} ready for pickup notification sent to driver {order_obj.assigned_driver.user.username}")
```
6. Next Steps & Considerations
Client-Side Implementation: Develop the driver application (web, mobile) to connect to ws/driver/, send the correct JSON messages, and react to incoming messages.

Error Handling: Implement more robust error handling and logging, especially for database operations and unexpected message formats.

Authentication & Authorization: Channels' AuthMiddlewareStack handles user authentication. Ensure your DriverProfile links correctly to a User object.

Scalability: For high-volume systems, consider using a production-ready channel layer backend (e.g., Redis).

Monitoring: Set up logging and monitoring for your WebSocket connections and message flow.

TODO comments: Address all TODO comments in the consumer code to integrate with other parts of your system (e.g., notifying restaurants, customers).

Order Assignment Logic: Implement the system that decides which driver an order is assigned to (e.g., nearest available driver). This logic will call dispatch_new_order.