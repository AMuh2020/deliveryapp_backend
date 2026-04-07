from users.models import DriverProfile, CustomerProfile
from orders.models import Order
from .models import DriverLocation
from asgiref.sync import sync_to_async
from django.utils import timezone
from django.contrib.gis.geos import Point

@sync_to_async
def get_customer_profile_service(user):
    try:
        return CustomerProfile.objects.select_related('user').get(user=user)
    except CustomerProfile.DoesNotExist:
        return None

@sync_to_async
def validate_order_ownership_service(user, order_id):
    try:
        customer = CustomerProfile.objects.get(user=user)
        return Order.objects.filter(id=order_id, customer=customer).exists()
    except Exception:
        return False

@sync_to_async
def get_order_tracking_data_service(order_id):
    """
    Get current tracking data for an order (status, driver location, ETA).
    """
    try:
        order = Order.objects.select_related('driver__user').get(id=order_id)
        driver = order.driver
        
        data = {
            "orderId": str(order.id),
            "status": order.status,
            "driverId": str(driver.user.id) if driver else None,
            "currentLocation": None,
            "eta": None
        }


        if driver and driver.current_location:
            data["currentLocation"] = {
                "latitude": driver.current_location.y,
                "longitude": driver.current_location.x
            }
        
        # Simple ETA placeholder (can be expanded with Google Maps API)
        from datetime import timedelta
        data["eta"] = (timezone.now() + timedelta(minutes=20)).isoformat()
        
        return data
    except Order.DoesNotExist:
        return None

@sync_to_async
def get_driver_profile_service(user):
    try:
        return DriverProfile.objects.select_related('user').get(user=user)
    except DriverProfile.DoesNotExist:
        return None

@sync_to_async
def get_driver_state_service(user):
    """
    Get driver's current status and active order if any.
    Returns a dictionary with status, phase, and order ID.
    """
    try:
        driver = DriverProfile.objects.select_related('user').get(user=user)
        
        if driver.driver_status == DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT:
            # Find current active order
            current_order = Order.objects.filter(
                driver=driver,
                status__in=[Order.Status.PAID, Order.Status.PREPARING, Order.Status.READY, Order.Status.ON_THE_WAY]
            ).first()
            
            if current_order:
                # Map order status to phase
                status_map = {
                    Order.Status.PAID: DriverProfile.AssignmentPhase.ASSIGNED,
                    Order.Status.PREPARING: DriverProfile.AssignmentPhase.EN_ROUTE_PICKUP,
                    Order.Status.READY: DriverProfile.AssignmentPhase.READY_FOR_PICKUP,
                    Order.Status.ON_THE_WAY: DriverProfile.AssignmentPhase.EN_ROUTE_DELIVERY
                }
                phase = status_map.get(current_order.status, DriverProfile.AssignmentPhase.ASSIGNED)
                
                return {
                    'status': DriverProfile.DriverStatus.ON_ORDER_ASSIGNMENT,
                    'phase': phase,
                    'driverId': str(driver.user.id),
                    'orderId': str(current_order.id),
                }
            else:
                # if no current order is found, update the driver status to available
                driver.driver_status = DriverProfile.DriverStatus.AVAILABLE
                driver.is_available = True
                driver.last_active = timezone.now()
                driver.save(update_fields=['driver_status', 'is_available', 'last_active'])
                return {
                    'status': DriverProfile.DriverStatus.AVAILABLE,
                    'driverId': str(driver.user.id)
                }
        
        return {
            'status': driver.driver_status or DriverProfile.DriverStatus.AVAILABLE,
            'driverId': str(driver.user.id)
        }
    except Exception as e:
        print(f"SERVICE ERROR: Error getting driver state: {e}")
        return {'status': DriverProfile.DriverStatus.AVAILABLE, 'driverId': str(user.id)}

@sync_to_async
def update_driver_location_service(user, latitude, longitude):
    """Save driver location and update current position on profile."""
    try:
        driver = DriverProfile.objects.get(user=user)
        point = Point(float(longitude), float(latitude), srid=4326)
        
        # Create location history
        DriverLocation.objects.create(
            driver=driver,
            location=point,
        )
        
        # Update current location on profile
        driver.current_location = point
        driver.last_active = timezone.now()
        driver.save(update_fields=['current_location', 'last_active'])
        return True
    except Exception as e:
        print(f"SERVICE ERROR: Error saving location: {e}")
        return False

@sync_to_async
def update_driver_status_service(user, status):
    """Update driver's availability status."""
    try:
        driver = DriverProfile.objects.get(user=user)
        driver.driver_status = status
        driver.is_available = (status == DriverProfile.DriverStatus.AVAILABLE)
        driver.last_active = timezone.now()
        driver.save(update_fields=['driver_status', 'is_available', 'last_active'])
        return True
    except Exception as e:
        print(f"SERVICE ERROR: Error updating driver status: {e}")
        return False

@sync_to_async
def get_customer_tracking_driver_service(driver_profile):
    """Find the customer ID who should be tracking this driver's location."""
    try:
        active_order = Order.objects.filter(
            driver=driver_profile,
            status__in=[Order.Status.ON_THE_WAY]
        ).select_related('customer__user').order_by('created_at').first()

        if active_order:
            return active_order.customer.user.id
        return None
    except Exception as e:
        print(f"SERVICE ERROR: Error getting customer tracking driver: {e}")
        return None

@sync_to_async
def validate_delivery_code_service(order_id, code):
    """Validate the delivery confirmation code."""
    try:
        order = Order.objects.get(id=order_id)
        return order.delivery_confirm_code == code
    except Order.DoesNotExist:
        return False

@sync_to_async
def get_order_details_service(order_id):
    """
    Get formatted order details for the driver.
    """
    from orders.serializers import AddressSerializer
    try:
        order = Order.objects.select_related('customer__user', 'business', 'business__address', 'delivery_address').get(id=order_id)
        address = AddressSerializer(order.delivery_address).data
        return {
            'orderId': str(order.id),
            'deliveryFee': str(order.delivery_fee),
            'pickupTimeEstimate': '10 min',
            'deliveryTimeEstimate': '25 min',
            'specialInstructions': order.special_instructions or '',
            'customerDetails': {
                'name': order.customer.user.get_full_name(),
                'phone': order.customer.user.phone_number,
                'address': {
                    'street': address.get('street_address'),
                    'city': address.get('city'),
                    'state': address.get('state'),
                    'postalCode': address.get('postal_code'),
                    'longitude': address.get('longitude'),
                    'latitude': address.get('latitude'),
                }
            },
            'businessDetails': {
                'name': order.business.name,
                'phone': order.business.phone_number,
                'type': order.business.business_type,
                'address': AddressSerializer(order.business.address).data,
            },
        }
    except Order.DoesNotExist:
        return None

@sync_to_async
def get_business_staff_profile_service(user):
    from users.models import BusinessStaffProfile
    try:
        return BusinessStaffProfile.objects.select_related('business').get(user=user)
    except BusinessStaffProfile.DoesNotExist:
        return None

@sync_to_async
def validate_business_staff_service(user, business_id):
    from users.models import BusinessStaffProfile
    try:
        return BusinessStaffProfile.objects.filter(user=user, business_id=business_id).exists()
    except Exception:
        return False

