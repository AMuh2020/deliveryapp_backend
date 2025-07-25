# delivery_app/services.py
from asgiref.sync import sync_to_async
from django.db import transaction
from django.utils import timezone
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

# Make sure to import your Order and Driver models
from .models import Order, DriverOrderAssignment
from users.models import DriverProfile

# If you need to access channels.layers.get_channel_layer directly in this service
# (e.g., if you want the service to send the WS push directly instead of relying on the signal)
# from channels.layers import get_channel_layer
# async_to_sync is needed if you call it from a synchronous context


# @sync_to_async # Decorate with sync_to_async if called from an async view/consumer
def  assign_order_to_driver_service(order_id):
    """
    Service function to handle the logic of assigning an order to an available driver.
    This function will be synchronous as it interacts directly with the ORM.
    """
    print(f"DEBUG: Starting order assignment service for order {order_id}.")
    try:
        order = Order.objects.get(id=order_id)

        if order.status != Order.Status.ACCEPTED:
            print(f"Order {order_id} is not in accepted status.")
            return False # Or raise an exception

        # --- Logic to find an eligible driver ---
        # 1. Get drivers that are available and recently active
        #    Assuming Driver model has is_available and last_active fields
        #    You might need to filter by geographic proximity here too.

        drivers_who_rejected = DriverOrderAssignment.objects.filter(order=order).only('driver')
        print(f"DEBUG: Drivers who rejected order {order_id}: {drivers_who_rejected}")
        threshold_time = timezone.now() - timezone.timedelta(minutes=10) # e.g., active in last 10 mins
        eligible_drivers = DriverProfile.objects.filter(
            is_available=True,
            driver_status=DriverProfile.DriverStatus.AVAILABLE,
            # last_active__gte=threshold_time
        )
        # ).exclude(drivers_who_rejected).order_by('?')
        print(f"DEBUG: Eligible drivers for order {order_id}: {eligible_drivers}")
        if not eligible_drivers.exists():
            print(f"No eligible drivers found for delivering order {order_id}.")
            return False # No driver found

        # For simplicity, pick the first eligible driver.
        # In a real app, you'd have a more sophisticated assignment algorithm (e.g., closest, lowest workload).
        selected_driver = eligible_drivers.first()
        print(f'Driver {selected_driver.user} being sent request to deliver order: {order_id}.')
        
        # create DriverOrderAssignment
        DriverOrderAssignment.objects.create(
            driver=selected_driver,
            order=order,
            status=DriverOrderAssignment.DriverOrderStatus.PENDING,
            assigned_at=timezone.now()
        )

        # send the request to the driver
        channel_layer = get_channel_layer()
        driver_user_id = selected_driver.user.id
        driver_group_name = f'driver_{driver_user_id}'

        try:
            async_to_sync(channel_layer.group_send)(
                driver_group_name,
                {
                    "type": "order_assignment_request",
                    "payload": {
                        "orderId": str(order_id),
                        "customerAddress": order.delivery_address.street_address if order.delivery_address else 'N/A',
                        "restaurantAddress": order.restaurant.restaurant_address.street_address if order.restaurant and order.restaurant.restaurant_address else 'N/A',
                        "pickupTimeEstimate": "10 min",  # You can calculate this based on distance
                        "deliveryTimeEstimate": "25 min",  # You can calculate this based on distance
                        "payout": float(order.delivery_fee),
                        "orderDetails": {
                            "orderId": str(order_id),
                            "restaurantName": order.restaurant.name if order.restaurant else 'N/A',
                            "customerName": order.customer.user.get_full_name() or order.customer.user.username,
                            "items": [{"name": item.product_name, "quantity": item.quantity} for item in order.items.all()],
                            "totalAmount": str(order.total_amount),
                            "deliveryFee": str(order.delivery_fee),
                            "specialInstructions": order.special_instructions or ''
                        }
                    }
                }
            )
            print(f"DEBUG: WS message sent to driver {selected_driver} for order {order_id}.")
        except Exception as e:
            print(f"ERROR: Failed to send WS message to driver {selected_driver}: {e}")

        # --- Assign the driver and update order status within a transaction ---
        # with transaction.atomic():
        #     order.driver = selected_driver
        #     order.status = 'assigned' # Set this new status
        #     order.save() # This save will trigger your pre_save signal!

        print(f"Order {order_id} assignment request being sent to to driver {selected_driver.user.username}.")
        return True # Assignment successful

    except Order.DoesNotExist:
        print(f"Order with ID {order_id} not found.")
        return False
    except Exception as e:
        print(f"Error during order assignment for order {order_id}: {e}")
        # Log the error, maybe mark order as unassignable or re-queue
        return False