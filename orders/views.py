from rest_framework.decorators import api_view, action, permission_classes
from rest_framework.response import Response
from rest_framework import status, viewsets
from .models import Order, OrderItem, OrderItemChoices
from .serializers import OrderSerializer, OrderCreateSerializer, OrderItemSendSerializer, OrderDetailSerializer
# # from django.contrib.auth.models import User
from rest_framework.views import APIView
# from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from users.models import CustomerProfile, RestaurantStaffProfile, DriverProfile
from restaurants.models import Restaurant
from restaurants.serializers import RestaurantSerializer
from restaurants.permissions import IsRestaurantStaffByPk
from locations.models import Address

class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer  # Assuming you have a serializer for creating orders
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        print(f"User requesting orders: {user}")
        # 1. Default for Superusers/Admins: See all orders
        if user.is_superuser:
            return Order.objects.all()

        # 2. Customers: See only their own orders
        if user.user_type == 'customer':
            customer = CustomerProfile.objects.filter(user=user).first()
            print(f"Customer profile for user {user.id}: {customer}")
            return Order.objects.filter(customer=customer)

        # 3. Drivers: See only orders assigned to them (and maybe specific statuses)
        if user.user_type == 'driver':
            # Orders where they are the driver
            driver = DriverProfile.objects.filter(user=user).first()
            return Order.objects.filter(driver=driver)

        # 4. Restaurant Owners: See orders for their restaurants
        if user.user_type == 'restaurant_staff':
            # restaurant staff can see orders for their restaurants
            staff_restaurant = RestaurantStaffProfile.objects.filter(user=user).first().restaurant
            return Order.objects.filter(restaurant=staff_restaurant)

        # If a user doesn't fit any of these roles (or if 'is_customer' etc. aren't on User model)
        # return an empty queryset to prevent any access
        return Order.objects.none()

    def create(self, request, *args, **kwargs):
        # print(f"Request data: {request.data}")
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # print(f"Serializer data: {serializer.data}")
        order = serializer.save(user=request.user)
        print(f"Order created: {order.id}, Total Amount: {order.total_amount}")

        # Optionally, send a push notification or perform other actions here
        # send_push_message(order.user, "Your order has been created successfully!")
        data = OrderSerializer(order).data
        # print(f"Order data to be returned: {data}")
        return Response(data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel_order(self, request, pk=None):
        print(f"Request data for cancelling order: {request.data}")
        try:
            order = self.get_object()
            if order.status in [Order.Status.CANCELLED_BY_CUSTOMER,
                                 Order.Status.CANCELLED_BY_RESTAURANT,
                                 Order.Status.CANCELLED_BY_SYSTEM,
                                 Order.Status.DELIVERED]:
                return Response({'error': 'Order is already cancelled'}, status=status.HTTP_200_OK)
            order.status = Order.Status.CANCELLED_BY_CUSTOMER
            order.save()
            return Response({'message': 'Order cancelled successfully'}, status=status.HTTP_200_OK)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

    # continue order FROM ORDER_CREATED --> PENDING_RESTAURANT_CONFIRMATION
    @action(detail=True, methods=['post'], url_path='continue')
    def continue_order(self, request, pk=None):
        try:
            order = self.get_object()
            if order.status == Order.Status.ORDER_CREATED:
                order.status = Order.Status.PENDING_RESTAURANT_CONFIRMATION
                order.save()
                return Response({'message': 'Order status updated to PENDING_RESTAURANT_CONFIRMATION'}, status=status.HTTP_200_OK)
            return Response({'error': 'Order cannot be continued'}, status=status.HTTP_400_BAD_REQUEST)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

    def list(self, request, *args, **kwargs):
        print(f"Request user: {request.user}")
        # customer = CustomerProfile.objects.filter(user=request.user).first()
        queryset = self.get_queryset()
        if request.user.user_type == 'restaurant_staff':
            serializer = OrderDetailSerializer(queryset, many=True, context={'request': request})
        else:
            serializer = OrderSerializer(queryset, many=True, context={'request': request})
        # for order in serializer.data:
        #     restaurant = Restaurant.objects.filter(id=order['restaurant']).first()
        #     restaurant_serializer = RestaurantSerializer(restaurant)
        #     order['restaurant'] = restaurant_serializer.data
        #     delivery_address = Address.objects.filter(id=order['delivery_address']).first()
        #     print(f"Delivery address for order {order['id']}: {delivery_address}")
        #     # TODO: consider using seperate request to get delivery address details
        #     if delivery_address:
        #         order['delivery_address'] = {
        #             'id': delivery_address.id,
        #             'address_name': delivery_address.address_name,
        #             'latitude': delivery_address.latitude,
        #             'longitude': delivery_address.longitude,
        #             # 'is_default': delivery_address.is_default,
        #             # 'saved_address': delivery_address.saved_address,
        #             # 'address_name': delivery_address.address_name,
        #         }
        #     else:
        #         order['delivery_address'] = None

        # print(f"Orders for: {serializer.data}")
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @action(detail=True, methods=['get'], url_path='items')
    def items(self, request, pk=None):
        try:
            order = self.get_object()
            # get all order items for the order
            order_items = OrderItem.objects.filter(order=order)
            # serialize the order items and include the menu item details
            serializer = OrderItemSendSerializer(order_items, many=True)
            # print(f"Order items for order {order.id}: {serializer.data}")
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
    

# custom endpoint to get orders for a specific restaurant
@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated, IsRestaurantStaffByPk])
def order_detail(request, pk=None, order_pk=None):
    restaurant = Restaurant.objects.get(pk=pk) # This gets the Restaurant instance for the given pk
    print(f"DEBUG: Processing request for Restaurant ID: {restaurant.id}")
    
    try:
        # Ensure the order belongs to this specific restaurant
        order = Order.objects.get(pk=order_pk, restaurant=restaurant)
    except Order.DoesNotExist:
        return Response({"detail": "Order not found for this restaurant."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = OrderDetailSerializer(order, context={'request': request})
        return Response(serializer.data)
    
    # elif request.method == 'PUT':
    #     # For PUT, typically all fields are sent. If status change logic is here, adapt similarly.
    #     serializer = OrderDetailSerializer(order, data=request.data, context={'request': request})
    #     serializer.is_valid(raise_exception=True)
    #     serializer.save() # This will trigger pre_save for other status changes
    #     return Response(serializer.data)
    
    elif request.method == 'PATCH':
        print(f"DEBUG: PATCH request data: {request.data}")
        # --- Capture old status before applying partial update ---
        old_status = order.status
        
        serializer = OrderDetailSerializer(order, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        
        # --- Save the order with updated data ---
        serializer.save() # This updates the order instance and saves to DB

        # since accepted is an intermediate state, we need to handle it
        if order.status == Order.Status.ACCEPTED:
            # switch to pending payment
            order.status = Order.Status.PENDING_PAYMENT
            order.save(update_fields=['status'])

        # --- Conditional Trigger for Driver Assignment ---
        # Check if the 'status' field was part of the PATCH request data
        # AND if the new status is one that triggers assignment.
        # AND if the status actually changed to avoid re-triggering.
        
        # We assume the PATCH request will include 'status': 'RESTAURANT_ACCEPTED' or 'PREPARING'
        # and Order.OrderStatus.PENDING_RESTAURANT_ACCEPTANCE is the initial state.
        
        # Check if the status has changed AND it's a trigger status
        # flow has been changed to accepted - pending payment - paid - assign driver
        # this is no longer needed
        print(f"DEBUG: Old status: {old_status}, New status: {order.status}")
        # if order.status != old_status and \
        #    order.status in [Order.Status.PAID]:
            
        #     print(f"DEBUG: Order {order.id} status changed from {old_status} to {order.status}. Initiating driver assignment.")
            
        #     # Call the assignment service.
        #     # Since assign_order_to_driver_service is @sync_to_async, it will run off the main event loop
        #     # The @action decorated view is synchronous by default, so direct call is fine.
        #     assign_order_to_driver_service(order.id)
            

        return Response(serializer.data)
    
    elif request.method == 'DELETE':
        order.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

# endpoint to simulate a order being assigned to a delivery driver
@api_view(['GET'])
@permission_classes([IsAdminUser])
def simulate_assign_order(request, driver_id):
    from .services import test_assign_order_to_driver
    test_assign_order_to_driver(driver_id)
    return Response({'message': 'Order assignment simulation triggered'}, status=status.HTTP_200_OK)