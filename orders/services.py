# delivery_app/services.py
from asgiref.sync import sync_to_async
from django.db import transaction
from django.utils import timezone

# Make sure to import your Order and Driver models
from .models import Order # Adjust import based on where Order model is
from users.models import DriverProfile # Adjust import based on where Driver model is

# If you need to access channels.layers.get_channel_layer directly in this service
# (e.g., if you want the service to send the WS push directly instead of relying on the signal)
# from channels.layers import get_channel_layer
# async_to_sync is needed if you call it from a synchronous context


# @sync_to_async # Decorate with sync_to_async if called from an async view/consumer
def assign_order_to_driver_service(order_id):
    """
    Service function to handle the logic of assigning an order to an available driver.
    This function will be synchronous as it interacts directly with the ORM.
    """
    print(f"DEBUG: Starting order assignment service for order {order_id}.")
    try:
        order = Order.objects.select_related('driver').get(id=order_id)

        if order.status != 'accepted':
            print(f"Order {order_id} is not in accepted status.")
            return False # Or raise an exception

        # --- Logic to find an eligible driver ---
        # 1. Get drivers that are available and recently active
        #    Assuming Driver model has is_available and last_active fields
        #    You might need to filter by geographic proximity here too.
        threshold_time = timezone.now() - timezone.timedelta(minutes=10) # e.g., active in last 10 mins
        eligible_drivers = DriverProfile.objects.filter(
            is_available=True,
            driver_state='available', # Assuming you have a state field to check availability
            # last_active__gte=threshold_time
        ).select_related('user').order_by('?') # Order by '?' for random, or add complex sorting

        if not eligible_drivers.exists():
            print(f"No eligible drivers found for order {order_id}.")
            return False # No driver found

        # For simplicity, pick the first eligible driver.
        # In a real app, you'd have a more sophisticated assignment algorithm (e.g., closest, lowest workload).
        selected_driver = eligible_drivers.first()
        print(f'Driver {selected_driver.user} selected for order {order_id}.')

        # --- Assign the driver and update order status within a transaction ---
        with transaction.atomic():
            order.driver = selected_driver
            order.status = 'assigned' # Set this new status
            order.save() # This save will trigger your pre_save signal!

        print(f"Order {order_id} successfully assigned to driver {selected_driver.user.username}.")
        return True # Assignment successful

    except Order.DoesNotExist:
        print(f"Order with ID {order_id} not found.")
        return False
    except Exception as e:
        print(f"Error during order assignment for order {order_id}: {e}")
        # Log the error, maybe mark order as unassignable or re-queue
        return False