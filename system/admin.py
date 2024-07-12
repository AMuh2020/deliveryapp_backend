from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, CustomerProfile, RestaurantProfile, RestaurantEmployee, DriverProfile

# Register your models here.
class CustomUserAdmin(UserAdmin):
    model = User
    list_display = ['username', 'email', 'phone', 'type']
    fieldsets = UserAdmin.fieldsets + (
        # (None, {'fields': ('address',)}),
        (None, {'fields': ('phone', 'type','fcm_token',)}),
    )

admin.site.register(User, CustomUserAdmin)
admin.site.register(CustomerProfile)
admin.site.register(RestaurantProfile)
admin.site.register(RestaurantEmployee)
admin.site.register(DriverProfile)