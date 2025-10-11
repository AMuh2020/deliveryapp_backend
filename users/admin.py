from django.contrib import admin
from django.contrib.auth.admin import UserAdmin # Import the default UserAdmin
from django.utils.translation import gettext_lazy as _ # For translatable strings

from .models import (
    CustomUser, 
    RestaurantStaffProfile, 
    CustomerProfile, 
    DriverProfile,
    OTP,
    LoginErrorLog
)
# --- Define your custom UserAdmin ---
class CustomUserAdmin(UserAdmin):
    
    # These define which fields appear in the list view of users in the admin
    list_display = (
        'id',          # Unique ID for the user
        'email',
        'phone_number', # Your custom field
        'user_type',    # Your custom field
        'is_staff',
        'is_active',
        'created_at',   # Your custom field
        'updated_at',   # Your custom field
    )
    # Add your custom fields to the search functionality
    search_fields = ('email', 'phone_number', 'first_name', 'last_name')
    # Add filters to the sidebar
    list_filter = ('user_type', 'is_staff', 'is_superuser', 'is_active', 'groups','is_test_user')

    readonly_fields = ('created_at', 'updated_at', 'last_login', 'date_joined')


    # This defines the fields that appear in the user detail page and their grouping
    fieldsets = (
        (None, {'fields': ('username', 'email','phone_number', 'password')}),
        (_('Personal info'), {'fields': ('first_name', 'last_name', 'fcm_token')}), 
        (_('Permissions'), {'fields': ('is_active', 'is_test_user', 'is_staff', 'is_superuser', 'user_type', 'groups', 'user_permissions')}),
        (_('Important dates'), {'fields': ('last_login', 'date_joined', 'created_at', 'updated_at')}), # Add your custom date fields
    )

    # This defines the fields for the "Add user" form
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'phone_number', 'user_type', 'usable_password', 'password1', 'password2'), # Include password2 for confirmation
        }),
        (_('Personal info'), {'fields': ('first_name', 'last_name', 'fcm_token')}),
        (_('Permissions'), {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        # Note: created_at and updated_at are auto_now_add/auto_now, so they are not usually set in admin
    )

    # This ensures many-to-many fields (like groups, user_permissions) use a nice horizontal filter widget
    filter_horizontal = ('groups', 'user_permissions')

class OTPAdmin(admin.ModelAdmin):
    list_display = ('id', 'phone_number', 'otp_code', 'status', 'created_at')
    search_fields = ('phone_number', 'otp_code')
    list_filter = ('status', 'created_at')
    readonly_fields = ('created_at',)

# --- Register your CustomUser model with your CustomUserAdmin ---
admin.site.register(CustomUser, CustomUserAdmin)

# --- Register other models if needed ---
admin.site.register(RestaurantStaffProfile)
admin.site.register(CustomerProfile)
admin.site.register(DriverProfile)
admin.site.register(OTP, OTPAdmin)
admin.site.register(LoginErrorLog)