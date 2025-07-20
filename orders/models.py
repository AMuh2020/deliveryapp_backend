from django.db import models
from django.utils import timezone
from users.models import DriverProfile, CustomerProfile, RestaurantStaffProfile
from restaurants.models import Restaurant, MenuItemOption, OptionChoice
from locations.models import Address
from restaurants.models import MenuItem
# from django.contrib.auth import get_user_model
from django.conf import settings
from django.db.models.signals import pre_save
from django.dispatch import receiver
from .messages import send_push_message
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from transactions.services import pay_restaurant, pay_driver


class Order(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('accepted', 'Restaurant Accepted'),
        # ('pending_assignment', 'Pending Assignment'),
        ('assigned', 'Assigned to Driver'),
        # ('awaiting_payment', 'Awaiting Payment'), # Both driver and restaurant have accepted
        ('paid', 'Payment Confirmed'), # Customer paid
        ('preparing', 'Preparing'),
        ('ready', 'Ready for Pickup'),
        ('on_the_way', 'On the Way'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
        ('failed', 'Failed'),
    )
    PAYMENT_STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    )
    PAYMENT_METHOD_CHOICES = (
        ('card', 'Card'),
        ('mobile_money', 'Mobile Money'),
        ('bank_transfer', 'Bank Transfer'),
        ('cash_on_delivery', 'Cash on Delivery'),
    )
    
    customer = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE, related_name='customer_orders')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.SET_NULL, null=True, related_name='restaurant_orders')
    driver = models.ForeignKey(DriverProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='driver_deliveries')
    delivery_address = models.ForeignKey(Address, on_delete=models.SET_NULL, null=True)
    order_date = models.DateTimeField(default=timezone.now)
    subtotal_amount = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    service_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES,null=True, blank=True)
    special_instructions = models.TextField(blank=True, null=True)
    estimated_delivery_time = models.DateTimeField(null=True, blank=True)
    actual_delivery_time = models.DateTimeField(null=True, blank=True)
    proof_of_delivery_image = models.ImageField(upload_to='pod_images/', null=True, blank=True)
    delivery_confirm_code = models.CharField(max_length=4, null=True, blank=True)  # Code for driver to confirm delivery
    # status timestamps
    accepted_at = models.DateTimeField(null=True, blank=True)
    assigned_at = models.DateTimeField(null=True, blank=True)
    preparing_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    picked_up_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    failed_at = models.DateTimeField(null=True, blank=True)
    # Consider adding `scheduled_delivery_time` for future orders
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # when status changes, do something like send notification to customer and driver
    def __str__(self):
        return f"Order {self.pk} - ({self.status})"

# This signal will be triggered before saving an Order instance
# It checks if the status has changed and sends a notification if it has
@receiver(pre_save, sender=Order)
def status_change_notification(sender, instance, **kwargs):
    if instance.pk:
        try:
            old_instance = sender.objects.get(pk=instance.pk)
        except sender.DoesNotExist:
            old_instance = None # This is a new instance

        
        if old_instance and old_instance.status != instance.status:
            # --- Notify Customer via FCM ---
            customer_message = {
                'title': 'Order Status Update',
                'type': 'order_status_update', # Customer-facing type
                'order_id': str(instance.pk),
                'status': str(instance.status),
            }
            if instance.customer and instance.customer.user and instance.customer.user.fcm_token:
                send_push_message(customer_message, instance.customer.user.fcm_token)
            
            # notify ALL restaurant staff via FCM
            if instance.restaurant:
                restaurant_staff_fcm_tokens = []
                restaurant_staffs = RestaurantStaffProfile.objects.filter(restaurant=instance.restaurant)
                for staff in restaurant_staffs:
                    # Only send to staff with a valid FCM token
                    if staff.user and staff.user.fcm_token:
                        restaurant_staff_fcm_tokens.append(staff.user.fcm_token)
                if restaurant_staff_fcm_tokens:
                    restaurant_message = {
                        'title': 'Order Status Update',
                        'type': 'order_status_update', # Restaurant-facing type
                        'order_id': str(instance.pk),
                        'status': str(instance.status),
                    }
                    send_push_message(restaurant_message, restaurant_staff_fcm_tokens, bulk=True)
                    print(f"DEBUG: Sent restaurant staff push notification for order {instance.pk} with status {instance.status}")

        # --- Order status update for driver ---
        if old_instance and old_instance.status != instance.status and instance.driver:
            # driver_message = {
            #     'title': 'Order Status Update',
            #     'type': 'order_status_update', # Driver-facing type
            #     'order_id': str(instance.pk),
            #     'status': str(instance.status),
            # }
            # if instance.driver.user and instance.driver.user.fcm_token:
            #     send_push_message(driver_message, instance.driver.user.fcm_token)

            # if instance is ready, different method
            if instance.status == 'ready':
                # Notify driver via WebSocket
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    f"driver_{instance.driver.user.id}",
                    {
                        "type": "order_ready_for_pickup",
                        "order_details": {
                            "order_id": str(instance.pk),
                            "restaurant_name": instance.restaurant.name if instance.restaurant else 'N/A',
                            "pickup_address": instance.restaurant.restaurant_address.street_address if instance.restaurant and instance.restaurant.restaurant_address else 'N/A',
                            "delivery_address": instance.delivery_address.street_address if instance.delivery_address else 'N/A',
                            "delivery_fee": str(instance.delivery_fee),
                            "customer_name": instance.customer.user.get_full_name() or instance.customer.user.username,
                        }
                    }
                )
            else:
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    f"driver_{instance.driver.user.id}",
                    {
                        "type": "order_status_update",
                        "order_id": str(instance.pk),
                        "status": str(instance.status),
                        "driver_id": instance.driver.user.id,
                    }
                )
            print(f"DEBUG: WS message sent to driver {instance.driver.user.username} for order {instance.pk} with status {instance.status}")
    
        # when order changes to delivered (HOPEFULLY 100% succesful, customer gets their order etc)
        # restaurant and driver paydays
        if old_instance and old_instance.status != instance.status and instance.driver and instance.restaurant:
            if instance.status == 'delivered':
                # Get fresh instances from database to ensure latest data
                from users.models import DriverProfile
                from restaurants.models import Restaurant
                fresh_driver = DriverProfile.objects.get(id=instance.driver.id)
                fresh_restaurant = Restaurant.objects.get(id=instance.restaurant.id)
                pay_driver(instance, fresh_driver, instance.delivery_fee)
                pay_restaurant(instance, fresh_restaurant, instance.subtotal_amount)




class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    menu_item = models.ForeignKey(MenuItem, on_delete=models.SET_NULL, null=True) # If product is deleted, keep order item
    product_name = models.CharField(max_length=255) # Store name to retain even if product is deleted
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    special_instructions = models.TextField(blank=True, null=True)
    # Store chosen options and their prices

# 
class OrderItemOption(models.Model):
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name='selected_options')
    menu_option = models.ForeignKey(MenuItemOption, on_delete=models.SET_NULL, related_name='menu_item_options', null=True)
    option_name = models.CharField(max_length=255)  # Store the name of the option in case the option is deleted
    price_impact = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)  # Store the price of the option

# aka OrderItemOptionChoices
class OrderItemChoices(models.Model):
    option = models.ForeignKey(OrderItemOption, on_delete=models.CASCADE, related_name='option_choices')
    choice = models.ForeignKey(OptionChoice, on_delete=models.SET_NULL, related_name='order_item_choices', null=True)
    choice_name = models.CharField(max_length=255)  # Store the name of the choice in case the choice is deleted
    choice_price_impact = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)  # Store the price impact of the choice

# helps keep track of which drivers were sent assignment requests for a specific order
class DriverOrderAssignment(models.Model):
    CHOICES = (
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('pending', 'Pending'),
    )
    
    pk = models.CompositePrimaryKey("driver", "order")
    driver = models.ForeignKey(DriverProfile, on_delete=models.DO_NOTHING, related_name='order_assignments')
    order = models.ForeignKey(Order, on_delete=models.DO_NOTHING, related_name='driver_assignments')
    status = models.CharField(max_length=10, default='pending', choices=CHOICES)  # 'accepted', 'rejected', 'pending'
    assigned_at = models.DateTimeField(auto_now_add=True)
    decision_at = models.DateTimeField(null=True, blank=True)  # When the makes their decision