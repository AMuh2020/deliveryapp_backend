from django.db import models
from django.utils import timezone
from users.models import DriverProfile, CustomerProfile
from restaurants.models import Restaurant, MenuItemOption, OptionChoice
from locations.models import Address
from restaurants.models import MenuItem
# from django.contrib.auth import get_user_model
from django.conf import settings
from django.db.models.signals import pre_save
from django.dispatch import receiver
from .messages import send_push_message


class Order(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('preparing', 'Preparing'),
        ('ready_for_pickup', 'Ready for Pickup'),
        ('picked_up', 'Picked Up'),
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
    # subtotal_amount = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    # service_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)  # Optional service fee
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES,null=True, blank=True)
    special_instructions = models.TextField(blank=True, null=True)
    estimated_delivery_time = models.DateTimeField(null=True, blank=True)
    actual_delivery_time = models.DateTimeField(null=True, blank=True)
    proof_of_delivery_image = models.ImageField(upload_to='pod_images/', null=True, blank=True)
    # Consider adding `scheduled_delivery_time` for future orders

    # when status changes, do something like send notification to customer and driver


# This signal will be triggered before saving an Order instance
# It checks if the status has changed and sends a notification if it has
@receiver(pre_save, sender=Order)
def status_change_notification(sender, instance, **kwargs):
    if instance.pk:
        old_instance = Order.objects.get(pk=instance.pk)
        if old_instance.status != instance.status:
            # Notify customer and driver about the status change
            # This is where you would implement your notification logic
            print(f"Order {instance.pk} status changed from {old_instance.status} to {instance.status}")
            message = {
                'title': 'Order Status Update',
                'type': 'order_status_update',
                'order_id': f"{instance.pk}",
                'status': f"{instance.status}",
            }
            print(f"instance {instance}, customer {instance.customer}, user {instance.customer.user}, fcm_token {instance.customer.user.fcm_token}")
            print(f"Sending push message to customer: {instance.customer.user.fcm_token}")
            send_push_message(message, instance.customer.user.fcm_token) # Notify customer

            # TODO: Notify driver if assigned
        




class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    menu_item = models.ForeignKey(MenuItem, on_delete=models.SET_NULL, null=True) # If product is deleted, keep order item
    product_name = models.CharField(max_length=255) # Store name to retain even if product is deleted
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    special_instructions = models.TextField(blank=True, null=True)
    # Store chosen options and their prices

# aka OrderItemOptionChoices
class OrderItemChoices(models.Model):
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name='order_items')
    # this shouldnt be deleted so its fine to use ForeignKey instead of a orderItemOption table
    option = models.ForeignKey(MenuItemOption, on_delete=models.CASCADE, related_name='item_options')
    choice = models.ForeignKey(OptionChoice, on_delete=models.CASCADE, related_name='order_item_choices')
    choice_name = models.CharField(max_length=255)  # Store the name of the choice in case the choice is deleted