from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.gis.db import models as gis_models




# This file defines the Address model for storing user addresses.
class Address(models.Model):
    User = get_user_model()
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses',blank=True, null=True)
    street_address = models.CharField(max_length=255)
    # only allow Ilorin in registration logic
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default='Nigeria')
    postal_code = models.CharField(max_length=10, blank=True, null=True)
    address_name = models.CharField(max_length=100, blank=True, null=True) # e.g., "Home", "Work"
    is_default = models.BooleanField(default=False)
    # a boolean field to indicate if it is a saved address of the user (i.e., not a temporary delivery address)
    saved_address = models.BooleanField(default=True)  # True if it's a saved address, False if it's a temporary delivery address

    # The geospatial field for storing latitude and longitude
    # srid=4326 is the Spatial Reference System Identifier for WGS84,
    # which is the standard for GPS coordinates (latitude/longitude in degrees).
    # blank=True, null=True allows for addresses without a precise location initially
    location = gis_models.PointField(srid=4326, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.address_name or 'Address'} - {self.street_address}, {self.city}, {self.state}, {self.country}"

    @property
    def latitude(self):
        return self.location.y if self.location else None # latitude is the Y coordinate

    @property
    def longitude(self):
        return self.location.x if self.location else None # longitude is the X coordinate

    class Meta:
        verbose_name_plural = "Addresses"

class DriverLocation(models.Model):
    driver = models.ForeignKey('users.DriverProfile', on_delete=models.CASCADE, related_name='driver_locations')
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='driver_locations', blank=True, null=True)  # Optional: link to an order during an order
    # The geospatial field for storing the driver's current location
    location = gis_models.PointField(srid=4326, blank=True, null=True)  # Store driver's current location
    timestamp = models.DateTimeField(auto_now=True)  # Automatically set to now when the location is updated

    def __str__(self):
        return f"{self.driver.user} - {self.location} at {self.timestamp}"