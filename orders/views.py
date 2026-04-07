from rest_framework.decorators import api_view, action, permission_classes
from rest_framework.response import Response
from rest_framework import status, viewsets
from .models import Order, OrderItem, OrderItemChoices
from .serializers import OrderSerializer, OrderCreateSerializer, OrderItemSendSerializer, OrderDetailSerializer
from .services import handle_order_status_change
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from users.models import CustomerProfile, BusinessStaffProfile, DriverProfile, CustomUser, UserType
from businesses.models import Business
from businesses.serializers import BusinessSerializer
from businesses.permissions import IsBusinessStaffByPk
from locations.models import Address

class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == 'create':
            return OrderCreateSerializer
        if self.request.user.user_type == UserType.BUSINESS_STAFF:
            return OrderDetailSerializer
        return OrderSerializer

    def get_queryset(self):
        user = self.request.user
        print(f"User requesting orders: {user}")
        # 1. Default for Superusers/Admins: See all orders
        if user.is_superuser:
            return Order.objects.all()

        # 2. Customers: See only their own orders
        if user.user_type == UserType.CUSTOMER:
            customer = CustomerProfile.objects.filter(user=user).first()
            print(f"Customer profile for user {user.id}: {customer}")
            return Order.objects.filter(customer=customer)

        # 3. Drivers: See only orders assigned to them (and maybe specific statuses)
        if user.user_type == UserType.DRIVER:
            # Orders where they are the driver
            driver = DriverProfile.objects.filter(user=user).first()
            return Order.objects.filter(driver=driver)

        # 4. Business Owners: See orders for their businesses (except those still being created)
        if user.user_type == UserType.BUSINESS_STAFF:
            # business staff can see orders for their businesses
            staff_profile = BusinessStaffProfile.objects.filter(user=user).first()
            if staff_profile:
                return Order.objects.filter(business=staff_profile.business).exclude(status=Order.Status.ORDER_CREATED)

        # If a user doesn't fit any of these roles (or if 'is_customer' etc. aren't on User model)
        # return an empty queryset to prevent any access
        return Order.objects.none()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save(user=request.user)
        # Return the created order using the read serializer for a clean response
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)
    
    @action(detail=False, methods=['get'], url_path='current-status')
    def current_status(self, request):
        """
        Get the status of a specific order if order_id is provided,
        otherwise get the latest order for the current user.
        """
        order_id = request.query_params.get('order_id')
        user = request.user
        
        # get_queryset() ensures the user only sees orders they are authorized for
        qs = self.get_queryset()
        
        if order_id:
            try:
                order = qs.get(pk=order_id)
            except (Order.DoesNotExist, ValueError):
                return Response({'error': 'Order not found or access denied'}, status=status.HTTP_404_NOT_FOUND)
        else:
            # Latest order based on queryset
            order = qs.order_by('-created_at').first()
            
        if not order:
            return Response({'message': 'No recent order found'}, status=status.HTTP_204_NO_CONTENT)
            
        serializer = self.get_serializer(order)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel_order(self, request, pk=None):
        try:
            order = self.get_object()
            if order.status in [Order.Status.CANCELLED_BY_CUSTOMER,
                                 Order.Status.CANCELLED_BY_BUSINESS,
                                 Order.Status.CANCELLED_BY_SYSTEM,
                                 Order.Status.DELIVERED]:
                return Response({'error': 'Order is already cancelled'}, status=status.HTTP_200_OK)
            
            handle_order_status_change(order.pk, Order.Status.CANCELLED_BY_CUSTOMER)
            return Response({'message': 'Order cancelled successfully'}, status=status.HTTP_200_OK)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

    # continue order: ORDER_CREATED -> PENDING (Customer checkout)
    #                 OR PENDING -> PENDING_PAYMENT (Wait for business to accept)
    @action(detail=True, methods=['post'], url_path='continue')
    def continue_order(self, request, pk=None):
        try:
            order = self.get_object()
            if order.status == Order.Status.ORDER_CREATED:
                handle_order_status_change(order.pk, Order.Status.PENDING)
                return Response({'message': 'Order submitted. Waiting for business to accept.', 'status': Order.Status.PENDING}, status=status.HTTP_200_OK)
            elif order.status == Order.Status.PENDING:
                # Business accepted or whatever, but normally this is done by simulate_business_accept
                handle_order_status_change(order.pk, Order.Status.PENDING_PAYMENT)
                return Response({'message': 'Order status updated to PENDING_PAYMENT'}, status=status.HTTP_200_OK)
            return Response({'error': f'Order cannot be continued from current status: {order.status}.'}, status=status.HTTP_400_BAD_REQUEST)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

    def list(self, request, *args, **kwargs):
        result = super().list(request, *args, **kwargs)
        # print(f"Result: {result.data}")
        return result
    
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

    

    @action(detail=True, methods=['post'], url_path='simulate-business-accept', permission_classes=[IsAdminUser])
    def simulate_business_accept(self, request, pk=None):
        try:
            order = self.get_object()
            if order.status != Order.Status.PENDING:
                return Response({'error': f'Order is in status {order.status}, not PENDING'}, status=status.HTTP_400_BAD_REQUEST)
            
            order = handle_order_status_change(order.pk, Order.Status.PENDING_PAYMENT)
            return Response({'message': 'Business confirmed order. Now awaiting payment.', 'order_id': order.pk, 'new_status': order.status}, status=status.HTTP_200_OK)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=True, methods=['post'], url_path='simulate-driver-accept', permission_classes=[IsAdminUser])
    def simulate_driver_accept(self, request, pk=None):
        from .models import DriverOrderAssignment
        from django.utils import timezone
        try:
            order = self.get_object()
            # find pending assignment
            assignment = DriverOrderAssignment.objects.filter(order=order, status=DriverOrderAssignment.DriverOrderStatus.PENDING).first()
            if not assignment:
                return Response({'error': 'No pending driver assignment found for this order'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Update assignment - this will trigger the pre_save signal to update the Order (set is_assigned=True)
            assignment.status = DriverOrderAssignment.DriverOrderStatus.ACCEPTED
            assignment.decision_at = timezone.now()
            assignment.save()
            
            # Refresh order from DB to get the updates from signal
            order.refresh_from_db()
            
            # Notify about assignment (status doesn't change)
            handle_order_status_change(order.pk, order.status) 
            
            return Response({
                'message': f'Driver {assignment.driver.user.username} accepted order successfully.',
                'order_id': order.pk,
                'status': order.status,
                'is_assigned': order.is_assigned,
                'driver': str(order.driver)
            }, status=status.HTTP_200_OK)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

@api_view(['POST'])
def simulate_next_step(request, pk=None):
    from .models import DriverOrderAssignment
    from django.utils import timezone
    from .services import assign_order_to_driver_service
    try:
        order = Order.objects.get(pk=pk)
        
        # Ensure it's marked as a test order
        if not order.is_test_order:
            order.is_test_order = True
            order.save(update_fields=['is_test_order'])
        
        current_status = order.status
        next_status = None
        message = ""
        
        # 1. Progression Logic
        if current_status == Order.Status.ORDER_CREATED:
            next_status = Order.Status.PENDING
            message = "Customer confirmed order details. Now PENDING (Waiting for Business)."
        
        elif current_status == Order.Status.PENDING:
            next_status = Order.Status.PENDING_PAYMENT
            message = "Business accepted order. Now PENDING_PAYMENT (Awaiting Customer Payment)."
        
        elif current_status == Order.Status.PENDING_PAYMENT:
            order.payment_status = Order.PaymentStatus.PAID
            order.save(update_fields=['payment_status'])
            next_status = Order.Status.PAID
            message = "Payment successful. Order is now PAID. System is seeking driver."
        
        elif current_status == Order.Status.PAID:
            # Driver Assignment is parallel to status now.
            # Let's simulate a driver assignment if not yet done.
            if not order.is_assigned:
                assignment = DriverOrderAssignment.objects.filter(order=order, status=DriverOrderAssignment.DriverOrderStatus.PENDING).first()
                if assignment:
                    assignment.status = DriverOrderAssignment.DriverOrderStatus.ACCEPTED
                    assignment.decision_at = timezone.now()
                    assignment.save() # Triggers signal to set order.is_assigned = True
                    message = f"Driver {assignment.driver.user.username} accepted assignment while order was PAID."
                else:
                    assign_order_to_driver_service(order.pk)
                    message = "Triggered driver search."
                
                order.status = Order.Status.PREPARING
                # order.save(update_fields=['status'])
                # order.refresh_from_db()
                # Trigger WS broadcast for assignment update
                handle_order_status_change(order.pk, order.status)
                return Response({'message': message, 'order_id': order.pk, 'new_status': order.status, 'is_assigned': order.is_assigned}, status=status.HTTP_200_OK)

            else:
                next_status = Order.Status.PREPARING
                message = "Driver already assigned. Business started preparing order."
        
        elif current_status == Order.Status.PREPARING:
            next_status = Order.Status.READY
            message = "Order is ready for pickup."
        
        elif current_status == Order.Status.READY:
            next_status = Order.Status.ON_THE_WAY
            message = "Driver picked up the order."
        
        elif current_status == Order.Status.ON_THE_WAY:
            next_status = Order.Status.DELIVERED
            message = "Order delivered successfully."
        
        else:
            return Response({'message': f'Order {order.pk} is already {current_status}. No further automated steps.', 'status': current_status}, status=status.HTTP_200_OK)

        if next_status:
            order = handle_order_status_change(order.pk, next_status)
        
        return Response({
            'message': message,
            'order_id': order.pk,
            'new_status': order.status,
            'payment_status': order.payment_status,
            'is_test_order': order.is_test_order
        }, status=status.HTTP_200_OK)
        
    except Order.DoesNotExist:
        return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

# custom endpoint to get orders for a specific business
@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated, IsBusinessStaffByPk])
def order_detail(request, pk=None, order_pk=None):
    business = Business.objects.get(pk=pk)
    
    try:
        # Ensure the order belongs to this specific business
        order = Order.objects.get(pk=order_pk, business=business)
    except Order.DoesNotExist:
        return Response({"detail": "Order not found for this business."}, status=status.HTTP_404_NOT_FOUND)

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
        serializer = OrderDetailSerializer(order, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        
        new_status = request.data.get('status')
        if new_status and new_status != order.status:
            order = handle_order_status_change(order.pk, new_status)
            # No longer need manual jump from ACCEPTED to PENDING_PAYMENT as it's part of the flow now
            serializer = OrderDetailSerializer(order, context={'request': request})
        else:
            serializer.save()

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