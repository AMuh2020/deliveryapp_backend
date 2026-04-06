from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from businesses.models import Business
from django.contrib.gis.db import models as gis_models
import uuid6

class CustomUserManager(BaseUserManager):
    def _create_user(self, identifier, password, user_type, **extra_fields):
        """
        Creates and saves a User with the given identifier (phone_number or email)
        and password, and user_type.
        """
        print(f"Creating user with identifier: {identifier}, user_type: {user_type}, extra_fields: {extra_fields}")
        if not user_type:
            raise ValueError('The user_type must be set')

        # Determine if identifier is phone_number or email based on user_type
        if user_type in ['customer', 'driver']:
            print(f"Creating user of type {user_type} with identifier: {identifier}")
            if not identifier:
                raise ValueError('Users of type customer or driver must have a phone_number')
            # customers wont use username, so we generate one from phone_number and first name for uniqueness
            gen_username = 'user_' + identifier
            # Normalize the phone number if needed (e.g., remove spaces, add country code prefix)
            user = self.model(username=gen_username, phone_number=identifier, user_type=user_type, **extra_fields)
        elif user_type == 'business_staff':
            if not identifier:
                raise ValueError('Users of type business_staff must have an email')
            identifier = self.normalize_email(identifier) # Normalize email for consistency
            user = self.model(email=identifier, user_type=user_type, **extra_fields)
        else: # For admin, we'll use username as normal
            if not identifier:
                raise ValueError('Admin users must have an email')
            user = self.model(username=identifier, user_type=user_type, **extra_fields)
        
        print(f"User created with username: {user.username}, phone_number: {user.phone_number}, email: {user.email}, user_type: {user.user_type}")
        user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_user(self, identifier, password=None, user_type='customer', **extra_fields):
        """
        Creates and saves a regular User with the given identifier (phone_number or email)
        and password.
        """
        print(f"Creating user with identifier: {identifier}, user_type: {user_type}, extra_fields: {extra_fields}")
        if not user_type:
            raise ValueError('User type must be provided (customer, driver, or restaurant_staff).')
        if user_type == 'admin':
            raise ValueError('Use create_superuser method for admin users.')

        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)

        return self._create_user(identifier, password, user_type, **extra_fields)
    
    # default create_superuser method from BaseUserManager
    def create_superuser(self, username, password=None, user_type='admin', **extra_fields):
        """
        Creates and saves a superuser with the given username, password, and user_type.
        """
        if not user_type:
            raise ValueError('Superuser must have a user_type.')
        
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self._create_user(username, password, user_type, **extra_fields)

class CustomUser(AbstractUser):
    # USER_TYPE_CHOICES = (
    #     ('customer', 'Customer'),
    #     ('driver', 'Driver'),
    #     ('business_staff', 'Business Staff'),
    #     ('admin', 'Admin'),
    # )
    class UserType(models.TextChoices):
        CUSTOMER = 'customer', 'Customer'
        DRIVER = 'driver', 'Driver'
        BUSINESS_STAFF = 'business_staff', 'Business Staff'
        ADMIN = 'admin', 'Admin'

    id = models.UUIDField(primary_key=True, default=uuid6.uuid7, editable=False)
    user_type = models.CharField(max_length=20, choices=UserType.choices, default=UserType.CUSTOMER)
    phone_number = models.CharField(max_length=15, unique=True, null=True, blank=True)
    # profile_picture = models.ImageField(upload_to='profile_pics/', null=True, blank=True)
    fcm_token = models.CharField(max_length=255, null=True, blank=True)  # For push notifications
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CustomUserManager()

    is_test_user = models.BooleanField(default=False)  # To identify test users

    def __str__(self):
        if self.user_type == 'business_staff' and self.email:
            return f"{self.email} ({self.user_type})"
        elif self.phone_number:
            return f"{self.phone_number} ({self.user_type})"
        return f"{self.username} ({self.user_type})" if self.username else f"User {self.id} ({self.user_type})"


class CustomerProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, primary_key=True)
    # address = models.ForeignKey(Address, on_delete=models.SET_NULL, null=True, blank=True, related_name='customer_profile')
    # Loyalty points, etc.
    # For future use, e.g., tracking order history, preferences
    # For analytics, we can add fields like:
    # number_of_orders = models.PositiveIntegerField(default=0)
    # total_spent = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    # favorite_cuisines = models.ManyToManyField(Cuisine, blank=True)
    # favorite_restaurants = models.ManyToManyField(Restaurant, blank=True, related_name='favorited_by_customers')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile of {self.user.first_name} ({self.user.user_type})"

class DriverProfile(models.Model):
    # DRIVER_STATE = (
    #     ('offline', 'Offline'),
    #     ('available', 'Online'),
    #     ('on_order_assignment', 'On Order Assignment'),
    #     ('en_route_pickup', 'En Route to Pickup'),
    #     ('en_route_customer', 'En Route to Customer'),
    # )
    class DriverStatus(models.TextChoices):
        OFFLINE = 'OFFLINE', 'Offline'
        AVAILABLE = 'AVAILABLE', 'Online'
        ON_ORDER_ASSIGNMENT = 'ON_ORDER_ASSIGNMENT', 'On Order Assignment'
    
    class AssignmentPhase(models.TextChoices):
        ASSIGNED = 'ASSIGNED', 'Assigned'
        EN_ROUTE_PICKUP = 'EN_ROUTE_PICKUP', 'En Route to Pickup'
        READY_FOR_PICKUP = 'READY_FOR_PICKUP', 'Ready for Pickup'
        EN_ROUTE_DELIVERY = 'EN_ROUTE_DELIVERY', 'En Route to Delivery'
        DELIVERED = 'DELIVERED', 'Delivered'

    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, primary_key=True, related_name='driver_profile')
    profile_picture = models.ImageField(upload_to='driver_pics/', null=True, blank=True)  # Driver's profile picture
    license_number = models.CharField(max_length=50, unique=True)
    vehicle_type = models.CharField(max_length=50)
    vehicle_make_model = models.CharField(max_length=100)
    vehicle_plate_number = models.CharField(max_length=20)
    is_available = models.BooleanField(default=False)
    last_active = models.DateTimeField(auto_now=True)  # Last time the driver was active
    driver_status = models.CharField(max_length=20, choices=DriverStatus.choices, default=DriverStatus.OFFLINE)
    # assignment_phase = models.CharField(max_length=20, choices=AssignmentPhase.choices, default=AssignmentPhase.ASSIGNED)
    # paystack reciept
    paystack_recipient_code = models.CharField(max_length=255, null=True, blank=True)
    # bank account name
    bank_account_name = models.CharField(max_length=100, null=True, blank=True)
    # current_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    # # postgres GIS field for storing driver's current location
    current_location = gis_models.PointField(srid=4326, null=True, blank=True)  # Using GIS PointField for latitude/longitude
    # new driver location model
    # Add fields for ID verification, bank details for payouts
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class BusinessStaffProfile(models.Model):
    BUSINESS_ROLES=(
        ("staff", "Staff"),
        ("manager", "Manager")
    )
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, primary_key=True)
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='staff_profiles')
    # TODO: add roles like manager and staff
    role = models.CharField(max_length=20, choices=BUSINESS_ROLES, default='staff' )
    def __str__(self):
        return f"Profile of {self.user.first_name}, for business {self.business.name}"
    

class OTP(models.Model):
    class OTPStatus(models.TextChoices):
        FAILED_TO_SEND = 'FAILED_TO_SEND', 'Failed to Send'
        SENT = 'SENT', 'Sent'
        VERIFIED = 'VERIFIED', 'Verified'
        VERIFICATION_FAILED = 'VERIFICATION_FAILED', 'Verification Failed'
    otp_code = models.CharField(max_length=4)
    phone_number = models.CharField(max_length=15)
    status = models.CharField(max_length=20, choices=OTPStatus.choices, default=OTPStatus.SENT)
    time_verified = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

# Driver registration request model
# this is used to manage driver registration requests
# currently 4 stages, phone number and passowrd (account creation),
# OTP verification
# then personal details, name age DOB,
# Then KYC document upload, type license, passport etc.
# Then finally admin approval or rejection
class DriverRegistrationRequest(models.Model):
    phone_number = models.CharField(max_length=15, unique=True)
    is_verified = models.BooleanField(default=False)  # Whether the phone number is verified
    personal_details = models.JSONField(null=True, blank=True)  # Store personal details like name, age, DOB
    kyc_document = models.ImageField(upload_to='kyc_documents/', null=True, blank=True)  # KYC document upload
    status = models.CharField(max_length=20, choices=[('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')], default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Driver Registration Request for {self.user.username} - Status: {self.status}"

class LoginErrorLog(models.Model):
    identifier = models.CharField(max_length=255)  # phone number or email used for login
    user_type = models.CharField(max_length=20, choices=CustomUser.USER_TYPE_CHOICES)
    error_message = models.TextField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    details = models.TextField(null=True, blank=True)  # Optional field for additional details
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Login error for {self.identifier} at {self.timestamp}"