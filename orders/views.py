from rest_framework.decorators import api_view, action
from rest_framework.response import Response
from rest_framework import status, viewsets
from .models import Order, OrderItem, OrderItemChoices
from .serializers import OrderSerializer, OrderCreateSerializer, OrderItemSerializer, OrderItemChoicesSerializer
# # from django.contrib.auth.models import User
from rest_framework.views import APIView
# from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated

# from django.contrib.auth import get_user_model

# User = get_user_model()
# from .messages import send_push_message
class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderCreateSerializer  # Assuming you have a serializer for creating orders
    # permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):
        # print(f"Request data: {request.data}")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # print(f"Serializer data: {serializer.data}")
        order = serializer.save(user=request.user)

        # Optionally, send a push notification or perform other actions here
        # send_push_message(order.user, "Your order has been created successfully!")

        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)
    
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