from django.db import models
from django.contrib.auth.models import AbstractUser
from restaurants.models import Restaurant

user_types = [
    ('customer', 'Customer'),
    ('restaurant', 'Restaurant'),
    ('driver', 'Driver'),
]

class User(AbstractUser):
    phone = models.CharField(max_length=100)
    # address = models.CharField(max_length=300)
    # two types of users: customer and restaurant
    type = models.CharField(max_length=100, default='customer', choices=user_types)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    fcm_token = models.CharField(max_length=255, null=True, blank=True)

    def __str__(self):
        return self.username

# Customer profile for an account for a customer, make orders
class CustomerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='customer_profile')
    phone = models.CharField(max_length=100)
    address = models.CharField(max_length=300)

    def __str__(self):
        return f"Profile of {self.user.username} - {self.user.type}"

# Restaurant profile for an account for a restaurant (manager/owner)
class RestaurantProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='restaurant_profile')
    # Restaurant model has the name, address, phone, email, description, image
    restaurant = models.OneToOneField(Restaurant, on_delete=models.CASCADE, related_name='restaurant_profile')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile of {self.user.username}"

# Restaurant employee model for an employee of a restaurant, see and accept orders
class RestaurantEmployee(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='restaurant_employee')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='employees')
    position = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.position} at {self.restaurant.name}"

# Driver profile for a driver account, see and deliver orders
class DriverProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='driver_profile')
    phone = models.CharField(max_length=100)
    address = models.CharField(max_length=300)
    vehicle = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile of {self.user.username}"