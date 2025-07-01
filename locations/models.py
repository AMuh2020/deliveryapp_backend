from django.db import models
from django.contrib.auth import get_user_model





# This file defines the Address model for storing user addresses.
class Address(models.Model):
    User = get_user_model()
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses',blank=True, null=True)
    street = models.CharField(max_length=255)
    # only allow Ilorin in registration logic
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default='Nigeria')
    postal_code = models.CharField(max_length=10, blank=True, null=True)
    latitude = models.DecimalField(max_digits=13, decimal_places=10)
    longitude = models.DecimalField(max_digits=13, decimal_places=10)
    address_name = models.CharField(max_length=100, blank=True, null=True) # e.g., "Home", "Work"
    is_default = models.BooleanField(default=False)
    # a boolean field to indicate if it is a saved address of the user (i.e., not a temporary delivery address)
    saved_address = models.BooleanField(default=True)  # True if it's a saved address, False if it's a temporary delivery address

    # TODO: Implement PostGIS GIS for better location handling
