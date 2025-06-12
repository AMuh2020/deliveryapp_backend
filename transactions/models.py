from django.db import models
from orders.models import Order
from django.contrib.auth import get_user_model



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
    entity_type = models.CharField(max_length=20, choices=(('customer', 'Customer'), ('driver', 'Driver'), ('business', 'Business'), ('admin', 'Admin')))
    entity_id = models.PositiveIntegerField() # Stores ID of the related entity (user, business)
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)
    payment_gateway_ref = models.CharField(max_length=255, blank=True, null=True) # Reference from payment provider
    status = models.CharField(max_length=20, choices=(('success', 'Success'), ('failed', 'Failed'), ('pending', 'Pending')), default='pending')
    completed_at = models.DateTimeField(null=True, blank=True)  # When the transaction was completed
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)