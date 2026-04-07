# delivery_app/services.py
from asgiref.sync import sync_to_async
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

# Make sure to import your Order and Driver models
from .models import Order, DriverOrderAssignment
from users.models import DriverProfile, BusinessStaffProfile
from .messages import send_push_message
from transactions.services import pay_business, pay_driver

# import timer
from .tasks import (
    driver_order_assignment_timer, 
    no_driver_found_reset, 
    business_order_acceptance_timer, 
    looking_for_driver_timer,
    ORDER_BUSINESS_ACCEPT_TIMEOUT,
    ORDER_DRIVER_ASSIGN_TIMEOUT,
    ORDER_LOOKING_FOR_DRIVER_TIMEOUT
)


# @sync_to_async # Decorate with sync_to_async if called from an async view/consumer
def assign_order_to_driver_service(order_id):
    """
    Service function to handle the logic of assigning an order to an available driver.
    This function will be synchronous as it interacts directly with the ORM.
    """
    print(f"DEBUG: Starting order assignment service for order {order_id}.")
    try:
        order = Order.objects.get(id=order_id)
        print(f'DEBUG: order status is {order.status}')
        
        if order.status not in [Order.Status.PAID, Order.Status.PREPARING, Order.Status.READY]:
            print(f"Order {order_id} is not in paid, preparing, or ready status.")
            return False

        rejected_driver_ids = DriverOrderAssignment.objects.filter(order=order).values_list('driver_id', flat=True)
        print(f"DEBUG: Drivers who rejected order {order_id}: {rejected_driver_ids}")
        
        eligible_drivers = DriverProfile.objects.filter(
            is_available=True,
            driver_status=DriverProfile.DriverStatus.AVAILABLE,
        ).exclude(user_id__in=rejected_driver_ids).order_by('?')
        
        print(f"DEBUG: Eligible drivers for order {order_id}: {eligible_drivers}")
        if not eligible_drivers.exists():
            print(f"No eligible drivers found for delivering order {order_id}.")
            no_driver_found_reset.using(run_after=timezone.now() + timedelta(seconds=10)).enqueue(str(order_id))
            return False

        selected_driver = eligible_drivers.first()
        print(f'Driver {selected_driver.user} being sent request to deliver order: {order_id}.')
        
        DriverOrderAssignment.objects.create(
            driver=selected_driver,
            order=order,
            status=DriverOrderAssignment.DriverOrderStatus.PENDING,
            assigned_at=timezone.now()
        )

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
                        "customerAddress": {
                            "street": order.delivery_address.street_address,
                            "city": order.delivery_address.city,
                            "state": order.delivery_address.state,
                            "postalCode": order.delivery_address.postal_code,
                            "latitude": order.delivery_address.latitude,
                            "longitude": order.delivery_address.longitude
                        },
                        "businessName": order.business.name,
                        "businessPhone": order.business.phone_number,
                        "businessAddress": {
                            "street": order.business.address.street_address,
                            "city": order.business.address.city,
                            "state": order.business.address.state,
                            "postalCode": order.business.address.postal_code,
                            "latitude": order.business.address.latitude,
                            "longitude": order.business.address.longitude
                        },
                        "pickupTimeEstimate": "10 min",
                        "deliveryTimeEstimate": "25 min", 
                        "payout": float(order.delivery_fee),
                        "distance": "5.2 km",
                        "numberOfItems": len(order.items.all())
                    }
                }
            )
            print(f"DEBUG: WS message sent to driver {selected_driver} for order {order_id}.")
        except Exception as e:
            print(f"ERROR: Failed to send WS message to driver {selected_driver}: {e}")

        driver_order_assignment_timer.using(run_after=timezone.now() + timedelta(seconds=ORDER_DRIVER_ASSIGN_TIMEOUT)).enqueue(str(order_id), str(selected_driver.user.id))
        return True

    except Order.DoesNotExist:
        print(f"Order with ID {order_id} not found.")
        return False
    except Exception as e:
        print(f"Error during order assignment for order {order_id}: {e}")
        return False

def handle_order_status_change(order_id, new_status):
    """
    Service function to handle all side effects of an order status change.
    This replaces the logic previously held in the pre_save signal.
    """
    print(f"DEBUG: Handling status change for order {order_id} to {new_status}")
    try:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=order_id)
            old_status = order.status
            
            if old_status != new_status:
                order.status = new_status
                print(f"Order {order_id} status changed from {old_status} to {new_status}")
                # Timestamp setting and logic transitions
                if new_status == Order.Status.PENDING:
                    business_order_acceptance_timer.using(run_after=timezone.now() + timedelta(seconds=ORDER_BUSINESS_ACCEPT_TIMEOUT)).enqueue(str(order.pk))
                elif new_status == Order.Status.PENDING_PAYMENT:
                    order.accepted_at = timezone.now()
                elif new_status == Order.Status.PAID:
                    print("Order has been paid for, assigning driver")
                    order.paid_at = timezone.now()
                    order.save() # Save status before calling assignment service which fetches from DB
                    # if not (order.business and order.business.own_riders):
                    looking_for_driver_timer.using(run_after=timezone.now() + timedelta(seconds=ORDER_LOOKING_FOR_DRIVER_TIMEOUT)).enqueue(str(order.pk))
                    assign_order_to_driver_service(order.pk)
                elif new_status == Order.Status.PREPARING:
                    order.preparing_at = timezone.now()
                elif new_status == Order.Status.READY:
                    order.ready_at = timezone.now()
                    # WS notification to driver
                    if order.driver:
                        channel_layer = get_channel_layer()
                        async_to_sync(channel_layer.group_send)(
                            f"driver_{order.driver.user.id}",
                            {
                                "type": "order_ready_for_pickup",
                                "messageType": "ORDER_READY_FOR_PICKUP",
                                "payload": {
                                    "orderId": str(order.pk),
                                    "businessName": order.business.name if order.business else 'N/A',
                                    "pickupAddress": order.business.address.street_address if order.business and order.business.address else 'N/A',
                                    "deliveryAddress": order.delivery_address.street_address if order.delivery_address else 'N/A',
                                    "deliveryFee": str(order.delivery_fee),
                                    "customerName": order.customer.user.get_full_name() or order.customer.user.username,
                                }
                            }
                        )
                elif new_status == Order.Status.ON_THE_WAY:
                    order.picked_up_at = timezone.now()
                elif new_status == Order.Status.DELIVERED:
                    order.delivered_at = timezone.now()
                    # Payment logic
                    if order.driver:
                        if not order.driver_cash_on_delivery:
                            pay_driver(order, order.driver, order.delivery_fee)
                    if order.business:
                        pay_business(order, order.business, order.subtotal_amount)
                elif new_status in [Order.Status.CANCELLED_BY_CUSTOMER,
                                Order.Status.CANCELLED_BY_BUSINESS,
                                Order.Status.CANCELLED_BY_DRIVER,
                                Order.Status.CANCELLED_BY_SYSTEM]:
                    order.cancelled_at = timezone.now()

                order.save()


            # --- Notifications ---
            # Prepare standardized payload
            ws_payload = {
                'orderId': str(order.pk),
                'status': str(new_status),
                'previousStatus': str(old_status) if 'old_status' in locals() else None,
                'isAssigned': order.is_assigned,
                'timestamp': timezone.now().isoformat()
            }


            # 1. BroadCast via WebSockets
            channel_layer = get_channel_layer()
            
            # To Customer
            if order.customer:
                async_to_sync(channel_layer.group_send)(
                    f"customer_{order.customer.user.id}",
                    {"type": "order_update", "payload": ws_payload}
                )
            
            # To Business Staff
            if order.business and new_status != Order.Status.ORDER_CREATED:
                async_to_sync(channel_layer.group_send)(
                    f"business_{order.business.id}",
                    {"type": "order_update", "payload": ws_payload}
                )
                
                # Special alert for NEW orders awaiting confirmation
                if new_status == Order.Status.PENDING:
                    async_to_sync(channel_layer.group_send)(
                        f"business_{order.business.id}",
                        {
                            "type": "new_order_alert", 
                            "payload": {
                                "orderId": str(order.pk),
                                "customerName": order.customer.user.get_full_name() or order.customer.user.username,
                                "totalAmount": str(order.total_amount),
                                "itemsCount": order.items.count()
                            }
                        }
                    )
            
            # To Specific Order Group (for anyone tracking this specific order)

            async_to_sync(channel_layer.group_send)(
                f"order_{order.pk}",
                {"type": "order_update", "payload": ws_payload}
            )

            # 1b. Specific notification for Driver Assignment
            if old_status == new_status and order.is_assigned and order.driver:
                assignment_payload = {
                    'orderId': str(order.pk),
                    'driver': {
                        'name': order.driver.user.get_full_name() or order.driver.user.username,
                        'phoneNumber': order.driver.user.phone_number,
                        'status': order.driver.driver_status
                    },
                    'timestamp': timezone.now().isoformat()
                }
                
                # To Customer
                if order.customer:
                    async_to_sync(channel_layer.group_send)(
                        f"customer_{order.customer.user.id}",
                        {"type": "driver_accepted_order", "payload": assignment_payload}
                    )
                
                # To Business Staff
                if order.business:
                    async_to_sync(channel_layer.group_send)(
                        f"business_{order.business.id}",
                        {"type": "driver_accepted_order", "payload": assignment_payload}
                    )

            # 2. Push Notifications (FCM) - Background Fallback
            # Notify Customer
            if order.customer and order.customer.user.fcm_token:
                send_push_message(
                    {'title': 'Order Update', 'type': 'order_status_update', 'order_id': str(order.pk), 'status': str(new_status)},
                    order.customer.user.fcm_token,
                    {'title': 'Order Update', 'body': f'Your order status is now {new_status}.'}
                )

            # Notify Business Staff
            if order.business and new_status != Order.Status.ORDER_CREATED:
                staff_tokens = BusinessStaffProfile.objects.filter(business=order.business).values_list('user__fcm_token', flat=True)
                valid_tokens = [t for t in staff_tokens if t]
                if valid_tokens:
                    send_push_message(
                        {'title': 'Order Update', 'type': 'order_status_update', 'order_id': str(order.pk), 'status': str(new_status)},
                        valid_tokens,
                        {'title': 'Order Update', 'body': f'Order {order.pk} is now {new_status}.'},
                        bulk=True
                    )
            
            return order


    except Order.DoesNotExist:
        print(f"Order {order_id} not found.")
        return None
    except Exception as e:
        print(f"Error handling status change for order {order_id}: {e}")
        return None

# test driver assignment
def test_assign_order_to_driver(driver_id):
    # get the driver
    driver = DriverProfile.objects.get(user__id=driver_id)
    
    # send a fake order
    channel_layer = get_channel_layer()
    try:
        async_to_sync(channel_layer.group_send)(
            f'driver_{driver.user.id}',
            {
                "type": "order_assignment_request",
                "payload": {
                    "orderId": "test123",
                    "customerAddress": {
                        "street": "123 Main St",
                        "city": "Test City",
                        "state": "CA",
                        "postalCode": "12345",
                        "latitude": 34.0522,
                        "longitude": -118.2437
                    },
                    "businessName": "Test Business",
                    "businessPhone": "987-654-3210",
                    "businessAddress": {
                        "street": "456 Oak Ave",
                        "city": "Anytown",
                        "state": "CA",
                        "postalCode": "67890",
                        "latitude": 34.0522,
                        "longitude": -118.2437
                    },
                    "pickupTimeEstimate": "10 min",  # You can calculate this based on distance
                    "deliveryTimeEstimate": "25 min",  # You can calculate this based on distance
                    "payout": '15.00',
                    "distance": "5.2 km", # You can calculate this based on actual distance
                    "numberOfItems": 3
                }
            }
        )
        print(f"DEBUG: Test WS message sent to driver {driver} for test order.")
    except Exception as e:
        print(f"ERROR: Failed to send WS message to driver {driver}: {e}")
