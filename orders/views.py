from rest_framework.decorators import api_view, action
from rest_framework.response import Response
from rest_framework import status, viewsets
from .models import Order, OrderItem, OrderItemChoices
from .serializers import OrderSerializer, OrderCreateSerializer, OrderItemSendSerializer, OrderItemChoicesSerializer
# # from django.contrib.auth.models import User
from rest_framework.views import APIView
# from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated
from users.models import CustomerProfile
from restaurants.models import Restaurant
from restaurants.serializers import RestaurantSerializer

# from django.contrib.auth import get_user_model

# User = get_user_model()
# from .messages import send_push_message
class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderCreateSerializer  # Assuming you have a serializer for creating orders
    permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):
        # print(f"Request data: {request.data}")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # print(f"Serializer data: {serializer.data}")
        order = serializer.save(user=request.user)
        print(f"Order created: {order.id}, Total Amount: {order.total_amount}")

        # Optionally, send a push notification or perform other actions here
        # send_push_message(order.user, "Your order has been created successfully!")
        data = OrderSerializer(order).data
        print(f"Order data to be returned: {data}")
        return Response(data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel_order(self, request, pk=None):
        print(f"Request data for cancelling order: {request.data}")
        try:
            order = self.get_object()
            if order.status == 'cancelled':
                return Response({'error': 'Order is already cancelled'}, status=status.HTTP_400_BAD_REQUEST)
            order.status = 'cancelled'
            order.save()
            return Response({'message': 'Order cancelled successfully'}, status=status.HTTP_200_OK)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
    
    def list(self, request, *args, **kwargs):
        print(f"Request user: {request.user}")
        customer = CustomerProfile.objects.filter(user=request.user).first()
        queryset = self.get_queryset().filter(customer=customer)
        serializer = OrderSerializer(queryset, many=True)
        # add restaurant name to each order
        for order in serializer.data:
            restaurant = Restaurant.objects.filter(id=order['restaurant']).first()
            restaurant_serializer = RestaurantSerializer(restaurant)
            order['restaurant'] = restaurant_serializer.data

        print(f"Orders for customer {customer.user.id}: {serializer.data}")
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @action(detail=True, methods=['get'], url_path='items')
    def items(self, request, pk=None):
        try:
            order = self.get_object()
            # get all order items for the order
            order_items = OrderItem.objects.filter(order=order)
            # serialize the order items and include the menu item details
            serializer = OrderItemSendSerializer(order_items, many=True)
            print(f"Order items for order {order.id}: {serializer.data}")
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)