import json
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.utils import timezone
from channels.layers import get_channel_layer


class CustomerConsumer(AsyncWebsocketConsumer):
    user = None
    customer_id = None
    customer_group_name = None
    customer_profile = None
    tracked_order = None
    order_id = None

    async def connect(self):

        self.order_id = self.scope['url_route']['kwargs']['order_id']
        print('Connecting customer consumer...')
        if not self.scope["user"].is_authenticated:
            print("WebSocket connection refused: User not authenticated.")
            await self.close(code=1008)
            return

        self.user = self.scope["user"]
        self.customer_id = self.user.id

        try:
            self.customer_profile = await self._get_customer_profile(self.user)
            if not self.customer_profile:
                print(f"WebSocket connection refused: Customer profile not found for user ID {self.user.id}.")
                await self.close(code=1008)
                return
            order_valid = await self._validate_order_ownership(self.order_id)
            if not order_valid:
                print(f"WebSocket connection refused: Order {self.order_id} does not belong to customer {self.user.id}.")
                await self.close(code=1008)
                return
            
        except Exception as e:
            print(f"Error retrieving customer profile for user {self.user.id}: {e}")
            await self.close(code=1011)
            return

        # Create customer group for targeted messaging
        self.customer_group_name = f'customer_{self.customer_id}'
        await self.channel_layer.group_add(self.customer_group_name, self.channel_name)
        await self.accept()

        # Phase 1: Initial Connection & Live Tracking Setup
        await self._handle_initial_connection()

    async def disconnect(self, close_code):
        if self.user and self.user.is_authenticated and self.customer_profile:
            print(f"WebSocket disconnected for customer: {self.user.username} with code: {close_code}")
            if self.customer_group_name:
                await self.channel_layer.group_discard(self.customer_group_name, self.channel_name)
        else:
            print(f"WebSocket disconnected with code: {close_code} (User not authenticated or profile not set)")

    # async def receive(self, text_data):
    #     if not self.user or not self.user.is_authenticated or not self.customer_profile:
    #         print("Received message from unauthenticated connection. Closing.")
    #         await self.close(code=1008)
    #         return

    #     try:
    #         data = json.loads(text_data)
    #         message_type = data.get('messageType')
    #         payload = data.get('payload', {})
    #         request_id = data.get('requestId')

    #         print(f"Customer {self.user.username} sent: {message_type}")

    #         # Route message based on type
    #         if message_type == 'REQUEST_ORDER_STATUS':
    #             await self._handle_order_status_request(payload, request_id)
    #         elif message_type == 'REQUEST_DRIVER_LOCATION':
    #             await self._handle_driver_location_request(payload, request_id)
    #         else:
    #             print(f"Unknown message type: {message_type}")

    #     except json.JSONDecodeError:
    #         print("Invalid JSON received")
    #     except Exception as e:
    #         print(f"Error processing message: {e}")

    # ==================== PHASE 1: INITIAL CONNECTION & LIVE TRACKING ====================
    # Handle customer app startup and live driver tracking setup
    
    async def _handle_initial_connection(self):
        """
        Phase 1: Start tracking the specific order provided in URL
        Order of operations:
        1. Get the specific order from database
        2. Validate order status is trackable
        3. Send LIVE_DRIVER_STATUS with initial driver location and status
        4. Set up real-time location tracking for this specific order
        """
        pass
        tracked_order = await self._get_specific_order(self.order_id)

        # if tracked_order:
        #     if await self._is_order_trackable(tracked_order):
        #         self.tracked_order = tracked_order
        #         # await self._start_live_tracking(tracked_order)
        #     else:
        #         await self._send_order_not_trackable(tracked_order.status)
        # else:
        #     print(f"No active order found for customer {self.user.username} with order ID {self.order_id}.")
    
    @sync_to_async
    def _validate_order_ownership(self, order_id):
        """
        Validate that the authenticated customer owns this order
        Order of operations:
        1. Get customer profile
        2. Check if order exists and belongs to this customer
        3. Return True if valid, False otherwise
        """
        from orders.models import Order
        from users.models import CustomerProfile
        
        try:
            customer = CustomerProfile.objects.get(user=self.user)
            order_exists = Order.objects.filter(
                id=order_id,
                customer=customer
            ).exists()
            return order_exists
        except Exception as e:
            print(f"Error validating order ownership: {e}")
            return False

    @sync_to_async
    def _get_specific_order(self, order_id):
        """
        Get a specific order by ID for this customer
        Order of operations:
        1. Validate order ownership
        2. Fetch order details if valid
        3. Return order object or None if not found
        """
        from orders.models import Order
        
        try:
            return Order.objects.select_related('driver__user').get(id=order_id, customer=self.customer_profile)
        except Order.DoesNotExist:
            return None

    # async def _start_live_tracking(self, order):
    #     """
    #     Start live driver tracking for customer's active order
    #     Order of operations:
    #     1. Get driver's current location from database
    #     2. Calculate estimated arrival time
    #     3. Send LIVE_DRIVER_STATUS message to customer
    #     4. Live updates will be sent directly to customer group when driver moves
    #     """
    #     driver_status = await self._get_driver_current_status(order)
        
    #     if driver_status:
    #         # Send initial driver status and location
    #         await self.send(text_data=json.dumps({
    #             "messageType": "LIVE_DRIVER_STATUS",
    #             "payload": {
    #                 "orderId": str(order.id),
    #                 "driverId": str(order.driver.user.id),
    #                 "currentLocation": driver_status['currentLocation'],
    #                 "status": driver_status['status'],
    #                 "estimatedArrivalTime": driver_status['estimatedArrivalTime']
    #             }
    #         }))
            
    #         print(f"Started live tracking for customer {self.user.username} - Order {order.id}")
    #     else:
    #         # Driver not found or no location available
    #         await self._send_driver_unavailable()

    # @sync_to_async
    # def _get_driver_current_status(self, order):
    #     """
    #     Get driver's current location and status
    #     Order of operations:
    #     1. Get driver from order
    #     2. Fetch latest location from DriverLocation model
    #     3. Map driver state to customer-friendly status
    #     4. Calculate estimated arrival time based on distance and traffic
    #     """
    #     from .models import DriverLocation
    #     from users.models import DriverProfile
        
    #     try:
    #         if not order.driver:
    #             return None
                
    #         driver = order.driver
            
    #         # Get driver's latest location
    #         latest_location = DriverLocation.objects.filter(
    #             driver=driver
    #         ).order_by('-timestamp').first()
            
    #         if not latest_location:
    #             # Fallback to driver profile location
    #             if driver.current_latitude and driver.current_longitude:
    #                 current_location = {
    #                     "latitude": float(driver.current_latitude),
    #                     "longitude": float(driver.current_longitude)
    #                 }
    #             else:
    #                 return None
    #         else:
    #             current_location = {
    #                 "latitude": latest_location.location.y,
    #                 "longitude": latest_location.location.x
    #             }

    #         # Map driver status to customer-friendly status
    #         status = self._map_driver_status_to_customer_status(driver.driver_status, order.status)

    #         # Calculate estimated arrival time (simplified - could use external routing API)
    #         estimated_arrival = self._calculate_estimated_arrival(order)
            
    #         return {
    #             'currentLocation': current_location,
    #             'status': status,
    #             'estimatedArrivalTime': estimated_arrival.isoformat() if estimated_arrival else None
    #         }
            
    #     except Exception as e:
    #         print(f"Error getting driver status: {e}")
    #         return None

    # def _map_driver_status_to_customer_status(self, driver_status, order_status):
    #     """Map driver and order statuses to customer-friendly status"""
    #     from orders.models import Order

    #     # Combine driver status and order status for accurate customer display
    #     if order_status == Order.Status.ASSIGNED:
    #         return 'EN_ROUTE_PICKUP'
    #     elif order_status == Order.Status.PREPARING:
    #         return 'AT_RESTAURANT'
    #     elif order_status == Order.Status.READY:
    #         return 'AT_PICKUP'
    #     elif order_status == Order.Status.ON_THE_WAY:
    #         return 'EN_ROUTE_DELIVERY'
    #     else:
    #         return 'UNKNOWN'

    def _calculate_estimated_arrival(self, order):
        """Calculate estimated arrival time (simplified calculation)"""
        from datetime import timedelta
        from orders.models import Order
        
        # Simplified calculation - in production, use routing APIs like Google Maps
        base_time = timezone.now()
        
        if order.status in [Order.Status.ASSIGNED, Order.Status.PREPARING]:
            # Driver is heading to restaurant + pickup time + delivery time
            estimated_minutes = 15 + 10 + 20  # 15 min to restaurant, 10 min pickup, 20 min delivery
        elif order.status == Order.Status.READY:
            # Driver is picking up + delivery time
            estimated_minutes = 5 + 20  # 5 min pickup, 20 min delivery
        elif order.status == Order.Status.ON_THE_WAY:
            # Driver is en route to customer
            estimated_minutes = 15  # 15 min delivery
        else:
            estimated_minutes = 30  # Default fallback
            
        return base_time + timedelta(minutes=estimated_minutes)

    # async def _send_no_active_order(self):
    #     """Notify customer they have no active orders"""
    #     await self.send(text_data=json.dumps({
    #         "messageType": "NO_ACTIVE_ORDER",
    #         "payload": {
    #             "message": "You have no active orders at this time."
    #         }
    #     }))

    # async def _send_driver_unavailable(self):
    #     """Notify customer that driver location is unavailable"""
    #     await self.send(text_data=json.dumps({
    #         "messageType": "DRIVER_UNAVAILABLE",
    #         "payload": {
    #             "message": "Driver location is currently unavailable."
    #         }
    #     }))

    # ==================== MESSAGE HANDLERS ====================
    # Handle incoming messages from customer app

    # async def _handle_order_status_request(self, payload, request_id):
    #     """
    #     Handle customer requesting current order status
    #     Order of operations:
    #     1. Extract orderId from payload (optional - can use active order)
    #     2. Get current order status from database
    #     3. Send order status response
    #     """
    #     order_id = payload.get('orderId')
        
    #     if order_id:
    #         order_status = await self._get_order_status_by_id(order_id)
    #     else:
    #         order_status = await self._get_active_order_status()
            
    #     if order_status:
    #         await self._send_ack_success(request_id, "Order status retrieved")
    #         await self.send(text_data=json.dumps({
    #             "messageType": "ORDER_STATUS_RESPONSE",
    #             "payload": order_status
    #         }))
    #     else:
    #         await self._send_ack_error(request_id, "Order not found or no active order")

    # async def _handle_driver_location_request(self, payload, request_id):
    #     """
    #     Handle customer requesting current driver location
    #     Order of operations:
    #     1. Get customer's active order
    #     2. Get driver's current location
    #     3. Send location response
    #     """
    #     if not self.active_order:
    #         await self._send_ack_error(request_id, "No active order found")
    #         return
            
    #     driver_status = await self._get_driver_current_status(self.active_order)
        
    #     if driver_status:
    #         await self._send_ack_success(request_id, "Driver location retrieved")
    #         await self.send(text_data=json.dumps({
    #             "messageType": "DRIVER_LOCATION_RESPONSE",
    #             "payload": {
    #                 "orderId": str(self.active_order.id),
    #                 "driverId": str(self.active_order.driver.user.id),
    #                 "currentLocation": driver_status['currentLocation'],
    #                 "timestamp": timezone.now().isoformat()
    #             }
    #         }))
    #     else:
    #         await self._send_ack_error(request_id, "Driver location unavailable")

    # ==================== DATABASE OPERATIONS ====================

    @sync_to_async
    def _get_customer_profile(self, user_instance):
        from users.models import CustomerProfile
        try:
            return CustomerProfile.objects.select_related('user').get(user=user_instance)
        except CustomerProfile.DoesNotExist:
            return None

    # @sync_to_async
    # def _get_order_status_by_id(self, order_id):
    #     from orders.models import Order
    #     try:
    #         order = Order.objects.select_related('driver__user').get(
    #             id=order_id,
    #             customer=self.customer_profile
    #         )
    #         return self._build_order_status_payload(order)
    #     except Order.DoesNotExist:
    #         return None

    # @sync_to_async
    # def _get_active_order_status(self):
    #     if self.active_order:
    #         return self._build_order_status_payload(self.active_order)
    #     return None

    # def _build_order_status_payload(self, order):
    #     """Build order status payload for customer"""
    #     return {
    #         "orderId": str(order.id),
    #         "status": order.status.upper(),
    #         "driverId": str(order.driver.user.id) if order.driver else None,
    #         "driverName": order.driver.user.get_full_name() if order.driver else None,
    #         "estimatedDeliveryTime": self._calculate_estimated_arrival(order).isoformat() if order else None,
    #         "lastUpdated": timezone.now().isoformat()
    #     }

    # ==================== HELPER METHODS ====================

    # async def _send_ack_success(self, request_id, message):
    #     """Send successful acknowledgment"""
    #     if request_id:
    #         await self.send(text_data=json.dumps({
    #             "messageType": "ACK_SUCCESS",
    #             "payload": {
    #                 "originalRequestId": request_id,
    #                 "message": message
    #             }
    #         }))

    # async def _send_ack_error(self, request_id, error_message):
    #     """Send error acknowledgment"""
    #     if request_id:
    #         await self.send(text_data=json.dumps({
    #             "messageType": "ACK_ERROR",
    #             "payload": {
    #                 "originalRequestId": request_id,
    #                 "error": error_message
    #             }
    #         }))

    # ==================== SERVER-TO-CLIENT METHODS ====================
    # These methods handle messages sent FROM the server TO the customer app
    # These are called from external services (like when driver updates location)

    async def live_driver_location_update(self, event):
        """
        Phase 1: Real-time driver location updates
        Called when driver sends location update and server broadcasts to customers
        Order of operations:
        1. Receive driver location update from driver consumer
        2. Validate this customer is tracking this driver's order
        3. Send location update to customer app
        """
        print(f"Received live driver location update for customer {self.user.username}")
        payload = event.get('payload', {})

        await self.send(text_data=json.dumps({
            "messageType": "LIVE_DRIVER_LOCATION_UPDATE",
            "payload": payload,
        }))
        print(f"Sent live location update to customer {self.user.username}")

    # async def driver_assignment_update(self, event):
    #     """
    #     Notify customer when a new driver is assigned to their order
    #     Order of operations:
    #     1. New driver accepts customer's order
    #     2. Server updates order assignment
    #     3. Server calls this method to notify customer
    #     4. Customer app updates driver information
    #     """
    #     payload = event.get('payload', {})
        
    #     await self.send(text_data=json.dumps({
    #         "messageType": "DRIVER_ASSIGNMENT_UPDATE",
    #         "payload": {
    #             "orderId": payload.get('orderId'),
    #             "driverId": payload.get('driverId'),
    #             "driverName": payload.get('driverName'),
    #             "driverPhoto": payload.get('driverPhoto'),
    #             "estimatedArrivalTime": payload.get('estimatedArrivalTime')
    #         }
    #     }))
    #     print(f"Sent driver assignment update to customer {self.user.username}")
