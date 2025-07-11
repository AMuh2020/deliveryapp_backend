from django.db import models
from orders.models import Order
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType



# Create your models here.
# class Transaction(models.Model):
#     user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
#     order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='transactions')
#     reference = models.CharField(max_length=255)
#     amount = models.DecimalField(max_digits=10, decimal_places=2)
#     sent_to = models.CharField(max_length=255)
#     created_at = models.DateTimeField(auto_now_add=True)
#     state = models.CharField(max_length=255 , default='pending')
#     completed_at = models.DateTimeField(null=True, blank=True)

#     def __str__(self):
#         return f'{self.reference} - {self.user.first_name} - {self.amount}'

class Transaction(models.Model):
    User = get_user_model()
    # This model tracks all financial movements
    TRANSACTION_TYPE_CHOICES = (
        ('order_payment', 'Order Payment'),
        ('driver_payout', 'Driver Payout'),
        ('business_payout', 'Business Payout'),
        ('commission', 'Commission'),
        ('refund', 'Refund'),
    )

    ENTITY_TYPE_CHOICES = (
        ('customer', 'Customer'),
        ('driver', 'Driver'),
        ('business', 'Business'),
        ('admin', 'Admin'),
    )
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    )

    # This is the key part for the GenericForeignKey
    # 1. A ForeignKey to ContentType
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    
    # 2. An ID field to store the primary key of the related object
    # It's common to name this `object_id` for clarity, matching Django's convention
    object_id = models.PositiveIntegerField()
    
    # 3. The GenericForeignKey itself.
    # It takes the names of the two fields we just defined.
    # It's a "virtual" field and doesn't create a column in the database.
    entity = GenericForeignKey('content_type', 'object_id')
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)
    payment_gateway_ref = models.CharField(max_length=255, blank=True, null=True) # Reference from payment provider
    payment_reciept_link = models.URLField(blank=True, null=True)  # Link to payment receipt or proof
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    completed_at = models.DateTimeField(null=True, blank=True)  # When the transaction was completed
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)