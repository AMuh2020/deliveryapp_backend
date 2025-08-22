from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Discount
from orders.models import Order
from orders.serializers import OrderSerializer


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def apply_discount(request, order_id=None):
    """
    Apply a discount code to an order.
    """
    discount_code = request.data.get("discount_code")
    try:
        discount = Discount.objects.get(code=discount_code)
    except Discount.DoesNotExist:
        return Response({"error": "Invalid discount code"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        order = Order.objects.get(id=order_id, customer__user=request.user)
    except Order.DoesNotExist:
        return Response({"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND)

    # check if order already has a discount
    if order.discount:
        return Response({"error": "Order already has a discount applied"}, status=status.HTTP_400_BAD_REQUEST)

    # flow
    # check if order is in a valid state for applying discounts
    if order.status not in [Order.Status.ORDER_CREATED]:
        return Response({"error": "Order is not in a valid state for applying discounts"}, status=status.HTTP_400_BAD_REQUEST)

    order.discount = discount
    if discount.is_percentage:
        discount_amount = order.total_amount * (discount.value / 100)
        order.discount_amount = discount_amount
        order.digital_payment_amount -= discount_amount
        order.total_amount -= discount_amount
    else:
        order.discount_amount = discount.value
        order.digital_payment_amount -= discount.value
        order.total_amount -= discount.value

    discount.used_count += 1
    discount.save()

    order.save()
    serializer = OrderSerializer(order)
    return Response({"message": "Discount applied successfully", "order": serializer.data}, status=status.HTTP_200_OK)
