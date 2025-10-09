import json
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.contrib.gis.geos import Point
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from users.models import DriverProfile


class DriverConsumer(AsyncWebsocketConsumer):
    user = None
    driver_id = None
    driver_group_name = None
    driver_profile = None

    async def connect(self):
        print('WEBSOCKET DEBUG: Connecting driver consumer...')
        if not self.scope["user"].is_authenticated:
            print("WEBSOCKET ERROR: WebSocket connection refused: User not authenticated.")
            await self.close(code=1008)
            return

        self.user = self.scope["user"]
        self.driver_id = self.user.id

        try:
            self.driver_profile = await self._get_driver_profile(self.user)
            if not self.driver_profile:
                print(f"WEBSOCKET ERROR: WebSocket connection refused: Driver profile not found for user ID {self.user.id}.")
                await self.close(code=1008)
                return
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error retrieving driver profile for user {self.user.id}: {e}")
            await self.close(code=1011)
            return
        print(f"WEBSOCKET DEBUG: WebSocket connection established for driver: {self.user.username} (ID: {self.driver_id})")
        self.driver_group_name = f'driver_{self.driver_id}'
        print(f"WEBSOCKET DEBUG: Driver group name set to: {self.driver_group_name}")
        await self.channel_layer.group_add(self.driver_group_name, self.channel_name)
        await self.accept()

        # Phase 1: Initial Connection & Status Check
        await self._handle_initial_connection()

    async def disconnect(self, close_code):
        if self.user and self.user.is_authenticated and self.driver_profile:
            # handle disconnection
            print(f"WEBSOCKET DEBUG: WebSocket disconnected for driver: {self.user.username} with code: {close_code}")
            if self.driver_group_name:
                await self.channel_layer.group_discard(self.driver_group_name, self.channel_name)
            # TODO: confirm this logic here, needs fixing
            # Don't change status of driver if during delivery, otherwise set to offline not_available
            if self.driver_profile.driver_status != DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT:
                await self._update_driver_status(DriverProfile.DriverStatus.OFFLINE)
            else:
                print(f"WEBSOCKET DEBUG: Driver {self.user.username} is currently on assignment, not changing status to offline.")
        else:
            print(f"WEBSOCKET DEBUG: WebSocket disconnected with code: {close_code} (User not authenticated or profile not set)")

    async def receive(self, text_data):
        if not self.user or not self.user.is_authenticated or not self.driver_profile:
            print("WEBSOCKET ERROR: Received message from unauthenticated connection. Closing.")
            await self.close(code=1008)
            return

        try:
            data = json.loads(text_data)
            message_type = data.get('messageType')
            payload = data.get('payload', {})
            request_id = data.get('requestId')

            print(f"WEBSOCKET DEBUG: Driver {self.user.username} sent: {message_type}")

            # Route message based on type
            if message_type == 'DRIVER_LOCATION_UPDATE':
                await self._handle_location_update(payload)
            elif message_type == 'DRIVER_ACCEPT_ORDER':
                await self._handle_order_acceptance(payload, request_id)
            elif message_type == 'DRIVER_REJECT_ORDER':
                await self._handle_order_rejection(payload, request_id)
            elif message_type == 'DRIVER_ORDER_PICKUP':
                await self._handle_order_pickup(payload, request_id)
            elif message_type == 'DRIVER_DELIVERY_COMPLETE':
                await self._handle_delivery_complete(payload, request_id)
            elif message_type == 'DRIVER_STATUS_UPDATE':
                await self._handle_status_update(payload, request_id)
            else:
                print(f"WEBSOCKET ERROR: Unknown message type: {message_type}")

        except json.JSONDecodeError:
            print("WEBSOCKET ERROR: Invalid JSON received")
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error processing message: {e}")

    # ==================== PHASE 1: INITIAL CONNECTION ====================
    # Handle driver app startup and state restoration
    
    async def _handle_initial_connection(self):
        """
        Phase 1: Check driver's last known state and restore or set to available
        Order of operations:
        1. Query driver's current status from database
        2. Check if driver was mid-delivery (ON_ASSIGNMENT)
        3. If yes: Send DRIVER_STATUS_RESTORE with order details
        4. If no: Set driver to AVAILABLE and notify frontend
        """
        driver_status = await self._get_driver_status()
        print(f"WEBSOCKET DEBUG: Driver status retrieved: {driver_status}")

        if driver_status['status'] == DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT:
            # Scenario 1: Driver was on assignment - restore status
            # get order details and send to driver
            order_details = await self._get_order_details(driver_status['orderId'])
            print(f'WEBSOCKET DEBUG: Order details for restoration: {order_details}')
            await self._restore_driver_status(driver_status, order_details)
        else:
            # Scenario 2: Driver was offline/available - set to available
            await self._set_driver_available()

    @sync_to_async
    def _get_driver_status(self):
        """
        Get driver's current status from database
        Order of operations:
        1. Fetch driver profile from database
        2. Check if driver is in active delivery status
        3. If yes: Find current active order and build status object
        4. If no: Return AVAILABLE status
        """
        # from users.models import DriverProfile
        from orders.models import Order
        
        try:
            print(f"WEBSOCKET DEBUG: Fetching status for driver {self.user.username} (ID: {self.user.id})")
            driver = DriverProfile.objects.select_related('user').get(user=self.user)
            
            # Check if driver is in active delivery state
            if driver.driver_status == DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT:
                # Find current active order
                current_order = Order.objects.filter(
                    driver=driver,
                    status__in=[Order.Status.ASSIGNED, Order.Status.PREPARING, Order.Status.READY, Order.Status.ON_THE_WAY]
                ).first()
                
                if current_order:
                    phase = self._map_order_status_to_phase(current_order.status)
                    return {
                        'status': DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT,
                        'phase': phase,
                        'driverId': str(driver.user.id),
                        'orderId': str(current_order.id),
                    }
            
            return {
                'status': DriverProfile.DriverStatus.AVAILABLE,
                'driverId': str(driver.user.id)
            }
            
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error getting driver state: {e}")
            return {'status': DriverProfile.DriverStatus.AVAILABLE, 'driverId': str(self.user.id)}

    def _map_order_status_to_phase(self, order_status):
        """Map order status to driver phase"""
        # from users.models import DriverProfile
        from orders.models import Order
        
        status_map = {
            Order.Status.ASSIGNED: DriverProfile.AssignmentPhase.ASSIGNED,
            Order.Status.PREPARING: DriverProfile.AssignmentPhase.EN_ROUTE_PICKUP,
            Order.Status.READY: DriverProfile.AssignmentPhase.READY_FOR_PICKUP,
            Order.Status.ON_THE_WAY: DriverProfile.AssignmentPhase.EN_ROUTE_DELIVERY
        }
        return status_map.get(order_status, DriverProfile.AssignmentPhase.ASSIGNED)

    async def _restore_driver_status(self, driver_status, order_details):
        """Restore driver to previous assignment status"""
        await self.send(text_data=json.dumps({
            "messageType": "DRIVER_STATUS_RESTORE",
            "status": driver_status['status'],
            "phase": driver_status.get('phase', DriverProfile.AssignmentPhase.ASSIGNED),
            "payload": order_details
        }))
        print(f"WEBSOCKET DEBUG: Restored driver {self.user.username} to ON_ASSIGNMENT status")


    async def _set_driver_available(self):
        """Set driver to available status"""
        await self._update_driver_status(DriverProfile.DriverStatus.AVAILABLE)
        await self.send(text_data=json.dumps({
            "messageType": "DRIVER_STATUS_UPDATE",
            "payload": {
                "driverId": str(self.user.id),
                "status": DriverProfile.DriverStatus.AVAILABLE
            }
        }))
        print(f"WEBSOCKET DEBUG: Set driver {self.user.username} to AVAILABLE")

    # ==================== MESSAGE HANDLERS ====================
    # These handle incoming messages from the driver app during different phases

    async def _handle_location_update(self, payload):
        """
        Handle driver location updates during any phase
        Order of operations:
        1. Extract lat/lng from payload
        2. Save to database with timestamp
        3. Update driver's current position
        4. Broadcast location to customers tracking this driver
        """
        latitude = payload.get('latitude')
        longitude = payload.get('longitude')
        
        if latitude is not None and longitude is not None:
            await self._save_driver_location(latitude, longitude)
            
            # Broadcast location update to customers tracking this driver
            await self._broadcast_location_to_customers(latitude, longitude)
            
            print(f"WEBSOCKET DEBUG: Location updated for driver {self.user.username}: {latitude}, {longitude}")

    async def _broadcast_location_to_customers(self, latitude, longitude):
        """
        Broadcast driver location to customer with active order
        Order of operations:
        1. Find the customer with active order assigned to this driver
        2. Send location update to the customer's WebSocket group
        """
        customer_id = await self._get_customer_tracking_driver()
        print(f"WEBSOCKET DEBUG: Customer ID for tracking: {customer_id}")
        # order
        
        
        if customer_id:
            location_payload = {
                # 'orderId': str(),  # Include order ID for context
                'driverId': str(self.user.id),
                'latitude': str(latitude),
                'longitude': str(longitude),
                'timestamp': timezone.now().isoformat()
            }
            
            # Send directly to the customer's group
            customer_group = f'customer_{customer_id}'
            await self.channel_layer.group_send(
                customer_group,
                {
                    'type': 'live_driver_location_update',  # Custom type for location updates
                    'payload': location_payload
                }
            )
            print(f"WEBSOCKET DEBUG: Broadcasted location update to customer group {customer_group}: {location_payload}")

    @sync_to_async
    def _get_customer_tracking_driver(self):
        """
        Get the customer with active order for this driver (only one customer per order)
        """
        from orders.models import Order
        
        try:
            # Get the active order for this driver (should only be one)
            active_order = Order.objects.filter(
                driver=self.driver_profile,
                status__in=[Order.Status.ON_THE_WAY]
            ).select_related('customer__user').order_by('created_at').first()

            if active_order:
                return active_order.customer.user.id
            return None
            
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error getting customer tracking driver: {e}")
            return None

    async def _handle_order_acceptance(self, payload, request_id):
        """
        Phase 2: Handle driver accepting an order assignment
        Order of operations:
        1. Extract orderId from payload
        2. Update order status to 'assigned'
        3. Update driver status to 'ON_ASSIGNMENT'
        4. Update assignment record to 'accepted'
        5. Send ACK_SUCCESS response
        6. Send status update to frontend
        """
        order_id = payload.get('orderId')
        
        if not order_id:
            await self._send_ack_error(request_id, "Missing orderId in payload")
            return
            
        success = await self._accept_order(order_id)
        print(f"WEBSOCKET DEBUG: Driver {self.user.username} accepting order {order_id}: success={success}")
        if success:
            await self._send_ack_success(request_id, "Order accepted successfully")

            # Send order details back to driver after acceptance
            order_details = await self._get_order_details(order_id)
            print(f"WEBSOCKET DEBUG: Order details for accepted order {order_id}: {order_details}")
            await self.send(text_data=json.dumps({
                "messageType": "ORDER_ACCEPTED_DETAILS",
                "payload": order_details
            }))

            await self._send_status_update(DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT, DriverProfile.AssignmentPhase.ASSIGNED)
            print(f"WEBSOCKET DEBUG: Driver {self.user.username} accepted order {order_id}")
        else:
            await self._send_ack_error(request_id, "Failed to accept order")

    async def _handle_order_rejection(self, payload, request_id):
        """
        Phase 2: Handle driver rejecting an order assignment
        Order of operations:
        1. Extract orderId and reason from payload
        2. Update assignment record to 'rejected'
        3. Trigger reassignment to another driver
        4. Send ACK_SUCCESS response
        """
        order_id = payload.get('orderId')
        reason = payload.get('reason', 'Driver rejected')
        
        if not order_id:
            await self._send_ack_error(request_id, "Missing orderId in payload")
            return
        
        success = await self._reject_order(order_id, reason)
        
        if success:
            await self._send_ack_success(request_id, "Order rejected")
            print(f"WEBSOCKET DEBUG: Driver {self.user.username} rejected order {order_id}: {reason}")
        else:
            await self._send_ack_error(request_id, "Failed to reject order")

    async def _handle_order_pickup(self, payload, request_id):
        """
        Phase 3: Handle order pickup confirmation from restaurant
        Order of operations:
        1. Extract orderId from payload
        2. Update order status to 'on_the_way'
        3. Update driver phase to 'EN_ROUTE_DELIVERY'
        4. Record pickup timestamp
        5. Send ACK_SUCCESS and status update
        """
        order_id = payload.get('orderId')
        
        if not order_id:
            await self._send_ack_error(request_id, "Missing orderId in payload")
            return
        
        success = await self._confirm_pickup(order_id)
        
        if success:
            await self._send_ack_success(request_id, "Pickup confirmed")
            await self._send_status_update(DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT, DriverProfile.AssignmentPhase.EN_ROUTE_DELIVERY)
            
            print(f"WEBSOCKET DEBUG: Driver {self.user.username} picked up order {order_id}")
        else:
            await self._send_ack_error(request_id, "Failed to confirm pickup")

    async def _handle_delivery_complete(self, payload, request_id):
        """
        Phase 4: Handle delivery completion with confirmation code
        Order of operations:
        1. Extract orderId and confirmationCode from payload
        2. Validate confirmation code against order
        3. Update order status to 'delivered'
        4. Reset driver status to 'AVAILABLE'
        5. Record delivery timestamp
        6. Send ACK_SUCCESS and status update
        """
        order_id = payload.get('orderId')
        confirmation_code = payload.get('confirmationCode')
        
        if not order_id:
            await self._send_ack_error(request_id, "Missing orderId in payload")
            return
            
        if not confirmation_code:
            await self._send_ack_error(request_id, "Missing confirmationCode in payload")
            return
        
        success = await self._complete_delivery(order_id, confirmation_code)
        
        if success:
            print(f"WEBSOCKET DEBUG: Driver {self.user.username} completed delivery for order {order_id} with confirmation code {confirmation_code}")
            await self._send_ack_success(request_id, "Delivery completed")
            await self._send_status_update(DriverProfile.DriverStatus.AVAILABLE)
            
            print(f"WEBSOCKET DEBUG: Driver {self.user.username} completed delivery for order {order_id}")
        else:
            await self._send_ack_error(request_id, "Invalid confirmation code or delivery failed")

    async def _handle_status_update(self, payload, request_id):
        """
        Handle driver manually changing availability status (AVAILABLE/OFFLINE)
        Order of operations:
        1. Extract status from payload
        2. Validate status value
        3. Update driver availability in database
        4. Send ACK_SUCCESS and status update
        """
        new_status = payload.get('status')  # DriverStatus values
        
        # Validate against DriverStatus choices
        valid_statuses = [DriverProfile.DriverStatus.AVAILABLE, DriverProfile.DriverStatus.OFFLINE]
        if new_status not in valid_statuses:
            await self._send_ack_error(request_id, f"Invalid status in payload. Must be {' or '.join(valid_statuses)}")
            return
            
        await self._update_driver_availability(new_status)
        await self._send_ack_success(request_id, f"Status changed to {new_status}")
        await self._send_status_update(new_status)
        print(f"WEBSOCKET DEBUG: Driver {self.user.username} status changed to {new_status}")

    # ==================== DATABASE OPERATIONS ====================

    @sync_to_async
    def _get_driver_profile(self, user_instance):
        
        try:
            return DriverProfile.objects.select_related('user').get(user=user_instance)
        except DriverProfile.DoesNotExist:
            return None

    @sync_to_async
    def _save_driver_location(self, latitude, longitude):
        from .models import DriverLocation
        from users.models import DriverProfile
        
        try:
            driver = DriverProfile.objects.get(user=self.user)
            DriverLocation.objects.create(
                driver=driver,
                location=Point(float(longitude), float(latitude), srid=4326),
            )
            # Update current location on driver profile
            driver.current_location = Point(float(longitude), float(latitude), srid=4326)
            driver.last_active = timezone.now()
            driver.save(update_fields=['current_location', 'last_active'])
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error saving location: {e}")

    @sync_to_async
    def _update_driver_status(self, status):
        from users.models import DriverProfile
        
        try:
            driver = DriverProfile.objects.get(user=self.user)
            driver.driver_status = status
            driver.is_available = (status == DriverProfile.DriverStatus.AVAILABLE)
            driver.last_active = timezone.now()
            driver.save(update_fields=['driver_status', 'is_available', 'last_active'])
            self.driver_profile = driver
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error updating driver status: {e}")

    @sync_to_async
    def _update_driver_availability(self, status):
        from users.models import DriverProfile
        
        try:
            driver = DriverProfile.objects.get(user=self.user)
            driver.driver_status = status
            driver.is_available = (status == DriverProfile.DriverStatus.AVAILABLE)
            driver.save(update_fields=['driver_status', 'is_available'])
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error updating availability: {e}")

    @sync_to_async
    def _accept_order(self, order_id):
        from orders.models import Order, DriverOrderAssignment
        from users.models import DriverProfile
        
        try:
            driver = DriverProfile.objects.get(user=self.user)
            order = Order.objects.get(id=order_id)
            
            # Update order
            order.status = Order.Status.ASSIGNED
            order.driver = driver
            # order.assigned_at = timezone.now() done by pre_save signal
            order.save(update_fields=['status', 'driver'])

            # change assignment to accepted
            assignment = DriverOrderAssignment.objects.get(driver=driver, order=order)
            assignment.status = DriverOrderAssignment.DriverOrderStatus.ACCEPTED
            assignment.decision_at = timezone.now()
            assignment.save(update_fields=['status', 'decision_at'])
            
            # Update driver status
            driver.driver_status = DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT
            driver.is_available = False
            driver.save(update_fields=['driver_status', 'is_available'])
            
            return True
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error accepting order: {e}")
            return False
    
    @sync_to_async
    def _get_order_details(self, order_id):
        """ Get details of the accepted order for the driver
        Order of operations:
        1. Fetch order by ID with related customer and restaurant
        2. Build response payload with order, customer, and restaurant details
        3. Return structured data for frontend
        example response:
        {
            "orderId": "o123",
            "deliveryFee": "5.00",
            "pickupTimeEstimate": "10 min",
            "deliveryTimeEstimate": "25 min",
            "customerDetails": {
                "name": "John Doe",
                "phone": "123-456-7890",
                "address": {
                    "street": "123 Main St",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701", 
                    "longitude": -89.6500,
                    "latitude": 39.7817
                }
            },
            "restaurantDetails": {
                "name": "Pizza Place",
                "phone": "987-654-3210",
                "address": {
                    "street": "456 Oak Ave",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "longitude": -89.6500,
                    "latitude": 39.7817
                }
            }
        }
        """
        from orders.models import Order
        from .serializers import AddressSerializer
        
        try:
            order = Order.objects.select_related('customer__user').select_related('restaurant').get(id=order_id)
            address = AddressSerializer(order.delivery_address).data
            print(f"WEBSOCKET DEBUG: address: {address}")
            return {
                'orderId': str(order.id),
                'deliveryFee': str(order.delivery_fee), # this is what the driver gets paid
                # TODO: setup calculate time estimates based on restaurant and customer locations
                'pickupTimeEstimate': '10 min',
                'deliveryTimeEstimate': '25 min',
                'specialInstructions': order.special_instructions or '',
                'customerDetails': {
                    'name': order.customer.user.get_full_name(),
                    'phone': order.customer.user.phone_number,
                    'address': {
                        'street': address.get('street_address'),
                        'city': address.get('city'),
                        'state': address.get('state'),
                        'postalCode': address.get('postal_code'),
                        'longitude': address.get('longitude'),
                        'latitude': address.get('latitude'),
                    }
                },
                'restaurantDetails': {
                    'name': order.restaurant.name,
                    'phone': order.restaurant.phone_number,
                    'address': AddressSerializer(order.restaurant.restaurant_address).data,
                },
                # 'items': [{'name': item.product_name, 'quantity': item.quantity} for item in order.items.all()],
            }
        except Order.DoesNotExist:
            return None

    @sync_to_async
    def _reject_order(self, order_id, reason):
        from orders.models import DriverOrderAssignment, Order
        # from orders.services import assign_order_to_driver_service
        
        try:
            driver = DriverProfile.objects.get(user=self.user)
            order = Order.objects.get(id=order_id)

            assignment = DriverOrderAssignment.objects.get(driver=driver, order=order)
            assignment.status = DriverOrderAssignment.DriverOrderStatus.REJECTED
            assignment.decision_at = timezone.now()
            assignment.save(update_fields=['status', 'decision_at'])
            
            # Trigger reassignment to another driver - MOVED TO model pre_save
            # assign_order_to_driver_service(order_id)
            
            return True
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error rejecting order: {e}")
            return False

    @sync_to_async
    def _confirm_pickup(self, order_id):
        from orders.models import Order
        from users.models import DriverProfile
        
        try:
            driver = DriverProfile.objects.get(user=self.user)
            order = Order.objects.get(id=order_id, driver=driver)
            
            order.status = Order.Status.ON_THE_WAY
            order.picked_up_at = timezone.now()
            order.save(update_fields=['status', 'picked_up_at'])
            
            # Driver status remains ON_ORDER_ASSIGNMENT (no change needed)
            # The assignment phase is tracked separately in the order status
            
            return True
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error confirming pickup: {e}")
            return False

    @sync_to_async
    def _complete_delivery(self, order_id, confirmation_code):
        from orders.models import Order
        from users.models import DriverProfile
        print(f"WEBSOCKET DEBUG: Completing delivery for order {order_id} with confirmation code {confirmation_code}")
        try:
            driver = DriverProfile.objects.get(user=self.user)
            order = Order.objects.get(id=order_id, driver=driver)
            
            # Validate confirmation code
            if order.delivery_confirm_code != confirmation_code:
                return False
            
            order.status = Order.Status.DELIVERED
            order.delivered_at = timezone.now()
            order.save(update_fields=['status', 'delivered_at'])
            
            # Reset driver to available
            driver.driver_status = DriverProfile.DriverStatus.AVAILABLE
            driver.is_available = True
            driver.save(update_fields=['driver_status', 'is_available'])

            return True
        except Exception as e:
            print(f"WEBSOCKET ERROR: Error completing delivery: {e}")
            return False

    # ==================== HELPER METHODS ====================

    async def _send_ack_success(self, request_id, message):
        """Send successful acknowledgment"""
        if request_id:
            await self.send(text_data=json.dumps({
                "messageType": "ACK_SUCCESS",
                "payload": {
                    "originalRequestId": request_id,
                    "message": message
                }
            }))

    async def _send_ack_error(self, request_id, error_message):
        """Send error acknowledgment"""
        if request_id:
            await self.send(text_data=json.dumps({
                "messageType": "ACK_ERROR",
                "payload": {
                    "originalRequestId": request_id,
                    "error": error_message
                }
            }))

    async def _send_status_update(self, status, phase=None):
        """Send driver status update"""
        print(f"WEBSOCKET DEBUG: Sending status update for driver {self.user.username}: {status}, phase: {phase}")
        payload = {
            "driverId": str(self.user.id),
            "status": status
        }
        if phase:
            payload["phase"] = phase
            
        await self.send(text_data=json.dumps({
            "messageType": "DRIVER_STATUS_UPDATE",
            "payload": payload
        }))

    # ==================== SERVER-TO-CLIENT METHODS ====================
    # These methods handle messages sent FROM the server TO the driver app

    async def order_assignment_request(self, event):
        # this is called in
        # orders.services.assign_order_to_driver_service
        """
        Send order assignment request to driver (Phase 2 trigger)
        Expected payload structure from your flow:
        {
            "orderId": "o789",
            "customerAddress": {
                "street": "123 Main St",
                "city": "Test City",
                "state": "CA",
                "postalCode": "12345",
                "latitude": "37.7749",
                "longitude": "-122.4194"
            },
            "restaurantName": "Testaurant",
            "restaurantPhone": "987-654-3210",
            "restaurantAddress": {
                "street": "456 Oak Ave",
                "city": "Food City",
                "state": "CA",
                "postalCode": "67890",
                "latitude": "37.7749",
                "longitude": "-122.4194"
            },
            "pickupTimeEstimate": "10 min",
            "deliveryTimeEstimate": "25 min", 
            "payout": 15.00,
            "distance": "5.2 km",
            "numberOfItems": 3
        }
        """
        await self.send(text_data=json.dumps({
            "messageType": "ORDER_ASSIGNMENT_REQUEST",
            "payload": event['payload']  # Fixed: Use payload from event
        }))
        print(f"WEBSOCKET DEBUG: Sent order assignment request to driver {self.user.username}")

    async def order_ready_for_pickup(self, event):
        """
        Notify driver that order is ready for pickup (Phase 3 trigger)
        Order of operations:
        1. Restaurant marks order as ready
        2. Server sends this message to driver
        3. Driver sees notification and heads to restaurant
        """
        await self.send(text_data=json.dumps({
            "messageType": "ORDER_READY_FOR_PICKUP", 
            "payload": {
                "orderId": event.get('order_id')  # Extract from event, wrap in payload
            }
        }))
        print(f"WEBSOCKET DEBUG: Notified driver {self.user.username} that order is ready for pickup")

    async def driver_force_offline(self, event):
        """
        Force driver offline (admin action or system timeout)
        Order of operations:
        1. Admin/system decides driver should go offline
        2. Send force offline message
        3. Close WebSocket connection
        """
        await self.send(text_data=json.dumps({
            "messageType": "DRIVER_FORCE_OFFLINE",
            "payload": {
                "reason": event.get('reason', 'Administrative action')  # Wrap in payload
            }
        }))
        print(f"WEBSOCKET DEBUG: Forced driver {self.user.username} offline: {event.get('reason', 'No reason provided')}")
        await self.close()  # Close connection after forcing offline
    
    async def order_ready_for_pickup(self, event):
        """
        Handle order ready for pickup notification from restaurant
        Send to driver app when restaurant marks order as ready
        """
        await self.send(text_data=json.dumps({
            'messageType': event['messageType'],
            'payload': event['payload']
        }))

    # async def order_status_update(self, event):
    #     """
    #     Handle general order status updates
    #     Send to driver app when order status changes
    #     """
    #     await self.send(text_data=json.dumps({
    #         'messageType': event['messageType'],
    #         'payload': event['payload']
    #     }))