from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, CustomerProfile, RestaurantProfile, RestaurantEmployee, DriverProfile

# Register your models here.
admin.site.register(User, UserAdmin)
admin.site.register(CustomerProfile)
admin.site.register(RestaurantProfile)
admin.site.register(RestaurantEmployee)
admin.site.register(DriverProfile)