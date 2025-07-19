from django.db import models
from django.contrib.auth import get_user_model
from orders.models import Order
from restaurants.models import Restaurant

class Review(models.Model):
    RATING_VALUES = [(i, str(i)) for i in range(1, 6)] # 1-5 scale
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='reviews')
    customer = models.ForeignKey('users.CustomerProfile', on_delete=models.CASCADE, related_name='restaurant_reviews')
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='reviews') # Optional link to order
    driver = models.ForeignKey('users.DriverProfile', on_delete=models.CASCADE, related_name='reviews') # Optional link to driver
    restaurant_rating = models.PositiveSmallIntegerField(
        choices=RATING_VALUES, default=3
    ) # 1-5 scale
    driver_rating = models.PositiveSmallIntegerField(
        choices=RATING_VALUES, default=3
    ) # 1-5 scale for driver
    comment = models.TextField(blank=True, null=True) # Optional review text for restaurant
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # unique_together = ('restaurant', 'user') # A user can only review a restaurant once
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} - {self.restaurant.name} ({self.restaurant_rating}) {self.driver.user.username} ({self.driver_rating})"