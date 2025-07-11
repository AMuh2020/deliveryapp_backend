from django.db import models
from django.contrib.gis.db import models as gis_models  # Import GIS models for geographic data
from django.contrib.auth import get_user_model

# Create your models here.

class DriverLocation(models.Model):
    """
    Model to store the driver's current location.
    This can be used to track the driver's real-time position.
    """
    driver = models.ForeignKey('users.DriverProfile', on_delete=models.CASCADE, related_name='locations')
    location = gis_models.PointField(srid=4326, null=True, blank=True)  # Using GIS PointField for latitude/longitude
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.driver.username} - {self.latitude}, {self.longitude} at {self.timestamp}"