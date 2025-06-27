from django.db import models
from django.contrib.auth import get_user_model


# User = get_user_model()

# Create your models here.
class Address(models.Model):
    # user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    street = models.CharField(max_length=255)
    # only allow Ilorin in registration logic
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default='Nigeria')
    postal_code = models.CharField(max_length=10, blank=True, null=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    address_name = models.CharField(max_length=100, blank=True, null=True) # e.g., "Home", "Work"
    is_default = models.BooleanField(default=False)
