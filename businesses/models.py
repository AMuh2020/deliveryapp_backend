from django.db import models
from django.utils import timezone

class Cuisine(models.Model):
    CUISINE_CHOICES = [
        ('Nigerian', 'Nigerian'),
        ('Chinese', 'Chinese'),
        ('Italian', 'Italian'),
        ('Fast Food', 'Fast Food'),
        ('Indian', 'Indian'),
        ('Mexican', 'Mexican'),
        ('Other', 'Other'),
    ]
    name = models.CharField(max_length=100, unique=True, choices=CUISINE_CHOICES)

    def __str__(self):
        return self.name

class Business(models.Model):
    BUSINESS_TYPE_CHOICES = [
        ('RESTAURANT', 'Restaurant'),
        ('RETAIL', 'Retail'),
        ('PHARMACY', 'Pharmacy'),
    ]
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    business_type = models.CharField(max_length=20, choices=BUSINESS_TYPE_CHOICES)
    address = models.ForeignKey('locations.Address', on_delete=models.SET_NULL, related_name='businesses', null=True)
    phone_number = models.CharField(max_length=20)
    email = models.EmailField(blank=True, default='')
    logo = models.ImageField(upload_to='business_logos/', null=True, blank=True)
    banner_image = models.ImageField(upload_to='business_banners/', null=True, blank=True)
    delivery_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    average_delivery_time = models.IntegerField(help_text="Estimated delivery time in minutes", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_open = models.BooleanField(default=True, help_text="Current operational status (e.g., accepting orders now)")
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.00)
    review_count = models.IntegerField(default=0)
    is_test_business = models.BooleanField(default=False)
    own_riders = models.BooleanField(default=False, help_text="Business has its own delivery fleet")
    
    # payout details
    account_number = models.CharField(max_length=20, null=True, blank=True)
    bank_name = models.CharField(max_length=100, null=True, blank=True)
    bank_code = models.CharField(max_length=10, null=True, blank=True)
    paystack_recipient_code = models.CharField(max_length=255, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.get_business_type_display()})"

class RestaurantProfile(models.Model):
    business = models.OneToOneField(Business, on_delete=models.CASCADE, related_name='restaurant_profile')
    cuisine_types = models.ManyToManyField(Cuisine, related_name='restaurants', blank=True)
    opening_time = models.TimeField()
    closing_time = models.TimeField()
    allow_reservations = models.BooleanField(default=False)

    def __str__(self):
        return f"Restaurant Profile for {self.business.name}"

class RetailCategory(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name

class RetailProfile(models.Model):
    business = models.OneToOneField(Business, on_delete=models.CASCADE, related_name='retail_profile')
    category = models.ForeignKey(RetailCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='retail_businesses')
    click_and_collect = models.BooleanField(default=False, help_text="Supports in-store pickup")
    return_policy = models.TextField(blank=True, null=True)
    delivery_notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"Retail Profile for {self.business.name}"
