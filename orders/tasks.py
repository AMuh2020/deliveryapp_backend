from celery import shared_task
import time
from .models import Order, DriverOrderAssignment
from delivery_app.celery import app

ORDER_RESTAURANT_ACCEPT_TIMEOUT = 300
ORDER_DRIVER_ASSIGN_TIMEOUT = 15
ORDER_LOOKING_FOR_DRIVER_TIMEOUT = 60

# restaurant order acceptance timer
@shared_task
def restaurant_order_acceptance_timer(object_id):
    """
    Task to handle the restaurant order acceptance timeout.
    object_id: The ID of the order object.
    """
    print(f'started restaurant order acceptance timer for order {object_id}')
    # The function will run for a certain amount of time
    time.sleep(ORDER_RESTAURANT_ACCEPT_TIMEOUT)

    # Check for a condition
    try:
        instance = Order.objects.get(pk=object_id)
        if instance.status == Order.Status.PENDING_RESTAURANT_CONFIRMATION:
            # Do something if the condition isn't met
            instance.status = Order.Status.CANCELLED_BY_RESTAURANT
            instance.cancelled_reason = "Restaurant did not accept the order in time."
            instance.save()
    except Order.DoesNotExist:
        print(f"Object with id {object_id} not found.")

# driver order assignment timer
@shared_task
def driver_order_assignment_timer(order_id, driver_id):
    """
    Task to handle the driver order assignment timeout. Driver has 15 seconds to accept the order.
    order_id: The ID of the order object.
    driver_id: The ID of the driver object.
    """
    print(f'started driver order assignment timer for order {order_id} and driver {driver_id}')
    # The function will run for a certain amount of time
    time.sleep(ORDER_DRIVER_ASSIGN_TIMEOUT)

    # Check if driver has accepted the order
    try:
        instance = DriverOrderAssignment.objects.get(order_id=order_id, driver_id=driver_id)
        if not instance.status == DriverOrderAssignment.DriverOrderStatus.ACCEPTED:
            instance.status = DriverOrderAssignment.DriverOrderStatus.REJECTED
            instance.save()
            # assigning new driver is done in model pre_save
    except DriverOrderAssignment.DoesNotExist:
        print(f"Object with order id {order_id} and driver id {driver_id} not found.")

# looking for driver timer
@shared_task
def looking_for_driver_timer(object_id):
    """
    Task to handle the driver looking for order timeout.
    object_id: The ID of the order object.
    """
    print(f'started looking for driver timer for order {object_id}')
    # The function will run for a certain amount of time
    time.sleep(ORDER_LOOKING_FOR_DRIVER_TIMEOUT)

    # Check for if order progressed or not
    try:
        instance = Order.objects.get(pk=object_id)
        if instance.status == Order.Status.PAID:
            # Do something if the condition isn't met
            instance.status = Order.Status.CANCELLED_BY_SYSTEM
            instance.cancelled_reason = "No Driver was found"
            instance.save()
    except Order.DoesNotExist:
        print(f"Object with id {object_id} not found.")

def cancel_timer(object_id):
    """
    cancel timer
    """
    app.control.revoke()