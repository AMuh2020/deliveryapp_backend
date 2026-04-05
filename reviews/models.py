from django.db import models
from django.contrib.auth import get_user_model
from orders.models import Order
from businesses.models import Business

class Review(models.Model):
    RATING_VALUES = [(i, str(i)) for i in range(1, 6)] # 1-5 scale
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='reviews', null=True, blank=True)
    customer = models.ForeignKey('users.CustomerProfile', on_delete=models.CASCADE, related_name='business_reviews', null=True, blank=True)
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='reviews', null=True, blank=True) # Link to order
    driver = models.ForeignKey('users.DriverProfile', on_delete=models.CASCADE, related_name='reviews', null=True, blank=True) # Optional link to driver
    
    business_rating = models.PositiveSmallIntegerField(
        choices=RATING_VALUES, default=3
    ) # 1-5 scale
    driver_rating = models.PositiveSmallIntegerField(
        choices=RATING_VALUES, default=3, null=True, blank=True
    ) # 1-5 scale for driver
    
    comment = models.TextField(blank=True, null=True) # Optional review text
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.customer.user.username} - {self.business.name} ({self.business_rating})"