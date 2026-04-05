from celery import shared_task
import time
from .models import Order, DriverOrderAssignment
from django.utils import timezone


ORDER_BUSINESS_ACCEPT_TIMEOUT = 300  # 5 minutes
ORDER_DRIVER_ASSIGN_TIMEOUT = 15  # 15 seconds
ORDER_LOOKING_FOR_DRIVER_TIMEOUT = 300  # 5 minutes

# business order acceptance timer
@shared_task(bind=True)
def business_order_acceptance_timer(self, order_id):
    """
    Task to handle the business order acceptance timeout.
    This task should be called with a countdown (e.g., 300s).
    """
    from .services import handle_order_status_change
    print(f'Checking business order acceptance for order {order_id}')
    
    try:
        order = Order.objects.get(pk=order_id)
        if order.status == Order.Status.PENDING_BUSINESS_CONFIRMATION:
            handle_order_status_change(order_id, Order.Status.CANCELLED_BY_BUSINESS)
            order.cancelled_reason = "Business did not accept the order in time."
            order.save(update_fields=['cancelled_reason'])
            print(f"Order {order_id} cancelled due to business timeout")
    except Order.DoesNotExist:
        print(f"Order {order_id} not found.")
    
    return f"Business timer completed for order {order_id}"

# driver order assignment timer
@shared_task(bind=True)
def driver_order_assignment_timer(self, order_id, driver_id):
    """
    Task to handle the driver order assignment timeout.
    This task should be called with a countdown (e.g., 15s).
    """
    from .services import assign_order_to_driver_service
    try:
        assignment = DriverOrderAssignment.objects.get(order_id=order_id, driver_id=driver_id)
        if assignment.status == DriverOrderAssignment.DriverOrderStatus.PENDING:
            assignment.status = DriverOrderAssignment.DriverOrderStatus.REJECTED
            assignment.decision_at = timezone.now()
            assignment.save()
            print(f"Driver {driver_id} timed out on order {order_id}, marked as rejected")
            # Try to assign another driver
            assign_order_to_driver_service(order_id)
    except DriverOrderAssignment.DoesNotExist:
        print(f"Assignment for order {order_id} and driver {driver_id} not found.")
    
    return f"Driver timer completed for order {order_id}"

# looking for driver timer
@shared_task(bind=True)
def looking_for_driver_timer(self, order_id):
    """
    Task to handle the driver search timeout. 
    This task should be called with a countdown (e.g., 300s).
    """
    try:
        order = Order.objects.get(pk=order_id)
        if order.status == Order.Status.PAID:
            from .services import handle_order_status_change
            handle_order_status_change(order_id, Order.Status.CANCELLED_BY_SYSTEM)
            order.cancelled_reason = "No driver was found within the time limit."
            order.save(update_fields=['cancelled_reason'])
            print(f"Order {order_id} cancelled - no driver found")
    except Order.DoesNotExist:
        print(f"Order {order_id} not found.")
    
    return f"Driver search timer completed for order {order_id}"

@shared_task(bind=True)
def no_driver_found_reset(self, order_id):
    """
    Retries driver assignment if no driver was found.
    This task should be called with a countdown (e.g., 10s).
    """
    from .services import assign_order_to_driver_service
    print(f"Retrying driver assignment for order {order_id}")
    assign_order_to_driver_service(order_id)