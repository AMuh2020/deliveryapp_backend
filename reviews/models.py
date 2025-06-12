from django.db import models
from django.contrib.auth import get_user_model
from orders.models import Order


class Review(models.Model):
    User = get_user_model()
    order = models.OneToOneField(Order, on_delete=models.CASCADE)
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='given_reviews')
    business_rating = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 6)])
    business_comment = models.TextField(blank=True, null=True)
    driver_rating = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 6)], null=True, blank=True)
    driver_comment = models.TextField(blank=True, null=True)
    review_date = models.DateTimeField(auto_now_add=True)