# from rest_framework.decorators import api_view, action
# from rest_framework.response import Response
# from rest_framework import status, viewsets
# from .models import Order, OrderItem
# from restaurants.models import Addon, FoodItem, Restaurant
# from .serializers import OrderSerializer, OrderItemSerializer
# # from django.contrib.auth.models import User
# from rest_framework.views import APIView
# from rest_framework.authtoken.models import Token
# from rest_framework.permissions import IsAuthenticated

# from django.contrib.auth import get_user_model

# User = get_user_model()
# from .messages import send_push_message

# class SaveOrderView(APIView):
#     permission_classes = [IsAuthenticated]
#     def post(self, request):
#         # user ID will be sent in the request
#         # get the user object
#         user_obj = request.user
#         if user_obj is None:
#             return Response({'error': 'Invalid User'}, status=status.HTTP_401_UNAUTHORIZED)
#         # itll contain a list of order items
#         data = request.data
#         print(data)
#         restaurant_obj = Restaurant.objects.get(id=data['restaurant_id'])
#         # create the order
#         order_obj = Order.objects.create(
#             user=user_obj,
#             restaurant=restaurant_obj,
#             restaurant_name=restaurant_obj.name,
#             delivery_address=data['delivery_address'],
#         )
#         order_obj.save()
#         # create the order items
#         for order_item in data['order_items']:
#             order_item_obj = OrderItem.objects.create(
#                 order=order_obj,
#                 food_item=FoodItem.objects.get(id=order_item['id']),
#                 quantity=order_item['quantity'],
#                 order_item_total=order_item['price'],
#             )
#             # add the addons to the order item
#             for addon in order_item['addons']:
#                 order_item_obj.addons.add(
#                     Addon.objects.get(id=addon['id'])
#                 )
#             # calculate the total for the order item
#             order_item_obj.order_item_total = order_item_obj.calculate_order_item_total()
#             order_item_obj.save()
#             print(order_item_obj.order_item_total)

#         # service fee
#         # order_obj.service_fee = order_obj.calculate_service_fee() create a function at some point
#         order_obj.service_fee = 300.0

#         # delivery fee
#         # order_obj.delivery_fee = order_obj.calculate_delivery_fee() create a function at some point
#         order_obj.delivery_fee = 500.0

#         # calculate the subtotal for the order
#         order_obj.subtotal = order_obj.calculate_subtotal()
#         # calculate the total for the order
#         order_obj.total = order_obj.calculate_total()
#         order_obj.save()
#         print(f"Total {order_obj.total}")
#         # rest api response, return the order id, service_fee, delivery_fee, subtotal, total
#         return Response({
#             'order_id': order_obj.id,
#             'service_fee': order_obj.service_fee,
#             'delivery_fee': order_obj.delivery_fee,
#             'subtotal': order_obj.subtotal,
#             'total': order_obj.total,
#         }, status=status.HTTP_201_CREATED)

# class OrdersViewSet(viewsets.ModelViewSet):
#     serializer_class = OrderSerializer

#     @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
#     def user_orders(self, request):
#         orders = Order.objects.filter(user=request.user).order_by('-created_at')
#         serializer = OrderSerializer(orders, many=True)
#         return Response(serializer.data, status=status.HTTP_200_OK)

#     @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
#     def order_details(self, request):
#         order_id = request.data['order_id']
#         order = Order.objects.get(id=order_id)
#         serializer = OrderSerializer(order)
#         return Response(serializer.data, status=status.HTTP_200_OK)
    
    
#     @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
#     def order_status(self, request):
#         order_id = request.data['order_id']
#         order = Order.objects.get(id=order_id)
#         return Response({'order_status':order.status}, status=status.HTTP_200_OK)
    
#     @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
#     def accept_check(self, request):
#         order_id = request.data['order_id']
#         order = Order.objects.get(id=order_id)
#         if order.status == 'cooking':
#             return Response({'message':'Order accepted'}, status=status.HTTP_200_OK)
#         elif order.status == 'pending':
#             return Response({'message':'Order pending'}, status=status.HTTP_202_ACCEPTED)
#         elif order.status == 'rejected':
#             # todo in future pass along the reason for rejection
#             return Response({'message':'Order rejected'}, status=status.HTTP_200_OK)
    
#     @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
#     def cancel_order(self, request):
#         order_id = request.data['order_id']
#         order = Order.objects.get(id=order_id)
#         order.status = 'cancelled'
#         order.save()
#         return Response({'message':'Order rejected'}, status=status.HTTP_200_OK)