from django.db import models
from django.utils import timezone
from users.models import DriverProfile, CustomerProfile, BusinessStaffProfile
from businesses.models import Business
from catalog.models import Product, Option, OptionChoice
from locations.models import Address
# from django.contrib.auth import get_user_model
from django.conf import settings
from django.db.models.signals import pre_save
from django.dispatch import receiver
from .messages import send_push_message
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from transactions.services import pay_business, pay_driver

# Import Celery tasks (avoid circular import by importing at module level)
def get_tasks():
    from .tasks import restaurant_order_acceptance_timer, looking_for_driver_timer, driver_order_assignment_timer
    return restaurant_order_acceptance_timer, looking_for_driver_timer, driver_order_assignment_timer


class Order(models.Model):
    # STATUS_CHOICES = (
    #     ('pending', 'Pending'),
    #     ('paid', 'Payment Confirmed'), # Customer paid
    #     ('accepted', 'Restaurant Accepted'),
    #     # ('pending_assignment', 'Pending Assignment'),
    #     ('assigned', 'Assigned to Driver'),
    #     # ('awaiting_payment', 'Awaiting Payment'), # Both driver and restaurant have accepted
    #     ('preparing', 'Preparing'),
    #     ('ready', 'Ready for Pickup'),
    #     ('on_the_way', 'On the Way'),
    #     ('delivered', 'Delivered'),
    #     ('cancelled', 'Cancelled'),
    #     ('failed', 'Failed'),
    # )
    class Status(models.TextChoices):
        ORDER_CREATED = 'ORDER_CREATED', 'Order Created'
        PENDING_BUSINESS_CONFIRMATION = 'PENDING_BUSINESS_CONFIRMATION', 'Pending Business Confirmation'
        ACCEPTED = 'ACCEPTED', 'Accepted by Business'
        PENDING_PAYMENT = 'PENDING_PAYMENT', 'Pending Payment'
        PAID = 'PAID', 'Paid'
        ASSIGNED = 'ASSIGNED', 'Driver Assigned'
        PREPARING = 'PREPARING', 'Preparing'
        READY = 'READY', 'Ready for Pickup'
        # PICKED_UP = 'PICKED_UP', 'Picked Up'
        ON_THE_WAY = 'ON_THE_WAY', 'On the Way'
        DELIVERED = 'DELIVERED', 'Delivered'
        # PAYMENT_FAILED = 'PAYMENT_FAILED', 'Payment Failed'
        CANCELLED_BY_CUSTOMER = 'CANCELLED_BY_CUSTOMER', 'Cancelled by Customer'
        CANCELLED_BY_BUSINESS = 'CANCELLED_BY_BUSINESS', 'Cancelled by Business'
        CANCELLED_BY_DRIVER = 'CANCELLED_BY_DRIVER', 'Cancelled by Driver'
        CANCELLED_BY_SYSTEM = 'CANCELLED_BY_SYSTEM', 'Cancelled by System'
    
    class PaymentStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PAID = 'PAID', 'Paid'
        FAILED = 'FAILED', 'Failed'
        REFUNDED = 'REFUNDED', 'Refunded'
    
    PAYMENT_METHOD_CHOICES = (
        ('card', 'Card'),
        ('mobile_money', 'Mobile Money'),
        ('bank_transfer', 'Bank Transfer'),
        ('cash_on_delivery', 'Cash on Delivery'),
    )
    
    customer = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE, related_name='customer_orders')
    business = models.ForeignKey(Business, on_delete=models.SET_NULL, null=True, related_name='business_orders')
    driver = models.ForeignKey(DriverProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='driver_deliveries')
    delivery_address = models.ForeignKey(Address, on_delete=models.SET_NULL, null=True)
    order_date = models.DateTimeField(default=timezone.now)
    
    delivery_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0.00) # fee that goes to driver
    service_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0.00) # Platform fee
    psp_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)  # Payment Service Provider fee
    subtotal_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00) # cost of the food/items
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00) # order total (subtotal) + all fees
    status = models.CharField(max_length=50, choices=Status.choices, default=Status.PENDING_PAYMENT)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES,null=True, blank=True)
    special_instructions = models.TextField(blank=True, null=True)
    estimated_delivery_time = models.DateTimeField(null=True, blank=True)
    actual_delivery_time = models.DateTimeField(null=True, blank=True)

    # TODO: change later
    digital_payment_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    # cash on delivery driver fee
    driver_cash_on_delivery = models.BooleanField(default=False)
    cash_payment_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    # all orders for first few months will be cash on delivery for driver fee

    # discount fields
    discount = models.ForeignKey('discounts.Discount', on_delete=models.SET_NULL, null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    # business type specific flags
    own_riders = models.BooleanField(default=False) # in business model
    
    # proof_of_delivery_image = models.ImageField(upload_to='pod_images/', null=True, blank=True)
    delivery_confirm_code = models.CharField(max_length=4, null=True, blank=True)  # Code for driver to confirm delivery
    # status timestamps
    paid_at = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    assigned_at = models.DateTimeField(null=True, blank=True)
    preparing_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    picked_up_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    failed_at = models.DateTimeField(null=True, blank=True)

    # cancelled_reason
    cancelled_reason = models.TextField(blank=True, null=True)

    # Consider adding `scheduled_delivery_time` for future orders
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # testing fields
    is_test_order = models.BooleanField(default=False)
    # TODO: add a test system

    # when status changes, do something like send notification to customer and driver
    def __str__(self):
        return f"Order {self.pk} - ({self.status})"

    def get_distance(self):
        if self.delivery_address and self.business:
            print(f"DEBUG: Calculating distance for order {self.pk} from {self.delivery_address} to {self.business.address}")
            print(f"DEBUG: Delivery address location: {self.delivery_address.location}, Business address location: {self.business.address.location}")
            return self.delivery_address.location.distance(self.business.address.location)
        return 0




class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True) # If product is deleted, keep order item
    product_name = models.CharField(max_length=255) # Store name to retain even if product is deleted
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    special_instructions = models.TextField(blank=True, null=True)
    # Store chosen options and their prices

# 
class OrderItemOption(models.Model):
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name='selected_options')
    option = models.ForeignKey(Option, on_delete=models.SET_NULL, related_name='order_options', null=True)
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
    class DriverOrderStatus(models.TextChoices):
        PENDING = 'PENDING', 'Driver response pending' # driver has been assigned
        ACCEPTED = 'ACCEPTED', 'Driver accepted order'
        REJECTED = 'REJECTED', 'Driver rejected order'
    driver = models.ForeignKey(DriverProfile, on_delete=models.CASCADE, related_name='order_assignments')
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='driver_assignments')
    status = models.CharField(max_length=10, default=DriverOrderStatus.PENDING, choices=DriverOrderStatus.choices)  # 'accepted', 'rejected', 'pending'
    # time to track when this order began being assigned - JANKY!!
    
    assigned_at = models.DateTimeField(auto_now_add=True)
    decision_at = models.DateTimeField(null=True, blank=True)  # When the driver makes their decision

@receiver(pre_save, sender=DriverOrderAssignment)
def assign_order_to_driver(sender, instance, **kwargs):
    # make sure its not new
    if instance.pk:
        # get old_instance
        old_instance = sender.objects.select_related('order').get(pk=instance.pk)
        # check if the change was status change
        if instance.status != old_instance.status:
            if instance.status == DriverOrderAssignment.DriverOrderStatus.REJECTED:
                # if driver rejects check timer hasn't elapsed
                if old_instance.order.accepted_at + timezone.timedelta(seconds=300) > timezone.now():
                    # if timer hasn't elapsed
                    print(f"DEBUG: Driver {instance.driver.user.username} rejected order {instance.order.id}. Reassigning...")
                    # find a new driver for the order
                    from .services import assign_order_to_driver_service
                    assign_order_to_driver_service(instance.order.id)