from celery import shared_task
import time
from .models import Order, DriverOrderAssignment
from django.utils import timezone


ORDER_RESTAURANT_ACCEPT_TIMEOUT = 300  # 5 minutes
ORDER_DRIVER_ASSIGN_TIMEOUT = 15  # 15 seconds
ORDER_LOOKING_FOR_DRIVER_TIMEOUT = 300  # 5 minutes

# restaurant order acceptance timer
@shared_task(bind=True)
def restaurant_order_acceptance_timer(self, order_id):
    """
    Task to handle the restaurant order acceptance timeout.
    order_id: The ID of the order object.
    """
    print(f'Started restaurant order acceptance timer for order {order_id}')
    
    # Wait for the timeout period
    time.sleep(ORDER_RESTAURANT_ACCEPT_TIMEOUT)
    # time.sleep(5)

    # Check the order status after timeout
    try:
        order = Order.objects.get(pk=order_id)
        if order.status == Order.Status.PENDING_RESTAURANT_CONFIRMATION:
            # Restaurant didn't accept in time
            order.status = Order.Status.CANCELLED_BY_RESTAURANT
            order.cancelled_reason = "Restaurant did not accept the order in time."
            order.save()
            print(f"Order {order_id} cancelled due to restaurant timeout")
        else:
            print(f"Order {order_id} was already processed (status: {order.status})")
    except Order.DoesNotExist:
        print(f"Order with id {order_id} not found.")
    
    return f"Restaurant timer completed for order {order_id}"

# driver order assignment timer
@shared_task(bind=True)
def driver_order_assignment_timer(self, order_id, driver_id):
    """
    Task to handle the driver order assignment timeout. Driver has 15 seconds to accept the order.
    order_id: The ID of the order object.
    driver_id: The ID of the driver object.
    """
    print(f'Started driver order assignment timer for order {order_id} and driver {driver_id}')
    
    # Wait for the timeout period
    time.sleep(ORDER_DRIVER_ASSIGN_TIMEOUT)

    # Check if driver has accepted the order
    try:
        assignment = DriverOrderAssignment.objects.get(order_id=order_id, driver_id=driver_id)
        if assignment.status != DriverOrderAssignment.DriverOrderStatus.ACCEPTED:
            # Driver didn't accept in time, mark as rejected
            assignment.status = DriverOrderAssignment.DriverOrderStatus.REJECTED
            assignment.decision_at = timezone.now()
            assignment.save()
            print(f"Driver {driver_id} timed out on order {order_id}, marked as rejected")
            # Note: Reassigning new driver is handled in model pre_save signal
        else:
            print(f"Driver {driver_id} already accepted order {order_id}")
    except DriverOrderAssignment.DoesNotExist:
        print(f"Assignment with order id {order_id} and driver id {driver_id} not found.")
    
    return f"Driver timer completed for order {order_id}, driver {driver_id}"

# looking for driver timer
@shared_task(bind=True)
def looking_for_driver_timer(self, order_id):
    """
    Task to handle the driver looking for order timeout.
    order_id: The ID of the order object.
    """
    print(f'Started looking for driver timer for order {order_id}')
    
    # Wait for the timeout period
    time.sleep(ORDER_LOOKING_FOR_DRIVER_TIMEOUT)
    # time.sleep(5)  # For testing purposes, reduce the wait time

    # Check if order progressed or not
    try:
        order = Order.objects.get(pk=order_id)
        if order.status == Order.Status.PAID:
            # No driver was found in time
            order.status = Order.Status.CANCELLED_BY_SYSTEM
            order.cancelled_reason = "No Driver was found"
            order.save()
            print(f"Order {order_id} cancelled - no driver found")
        else:
            print(f"Order {order_id} progressed beyond PAID status (status: {order.status})")
    except Order.DoesNotExist:
        print(f"Order with id {order_id} not found.")
    
    return f"Driver search timer completed for order {order_id}"

@shared_task(bind=True)
def no_driver_found_reset(self, order_id):
    """
    Task if no driver currently online, holds for 10 seconds, then attempts to find a driver again
    """
    from .services import assign_order_to_driver_service
    time.sleep(10)
    print(f"Attempting to find a driver for order {order_id} after waiting")
    # Logic to find a driver goes here
    # This could be a call to the assign_order_to_driver_service function
    assign_order_to_driver_service(order_id)