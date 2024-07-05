from django.db import models
from orders.models import Order
from django.contrib.auth import get_user_model

User = get_user_model()

# Create your models here.
class Transaction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='transactions')
    reference = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    sent_to = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    state = models.CharField(max_length=255 , default='pending')
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'{self.reference} - {self.user.first_name} - {self.amount}'