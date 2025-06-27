from django.db import models
from django.contrib.auth import get_user_model # Best practice for custom user models
from django.utils import timezone



class Restaurant(models.Model):
    restaurant_name = models.CharField(max_length=255) # Specific name
    address = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    phone_number = models.CharField(max_length=15)
    email = models.EmailField()
    logo = models.ImageField(upload_to='restaurant_logos/', null=True, blank=True) # Logo image
    # banner_image = models.ImageField(upload_to='restaurant_banners/', null=True, blank=True) # Banner for display
    # banner_image = models.ImageField(upload_to='restaurant_banners/', null=True, blank=True) # Banner for display
    delivery_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    min_order_value = models.DecimalField(max_digits=6, decimal_places=2, default=0.00, blank=True, null=True) # Optional minimum for order
    average_delivery_time_minutes = models.PositiveSmallIntegerField(null=True, blank=True) # E.g., 30-45 minutes
    is_active = models.BooleanField(default=True) # For admin to enable/disable restaurant
    description = models.TextField(blank=True, null=True) # Short description of the restaurant
    # Timings (simple for MVP, consider a separate model for complex schedules)
    opening_time = models.TimeField()
    closing_time = models.TimeField()

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.restaurant_name

    # Helper method to check if restaurant is currently open (backend logic)
    def is_currently_open(self):
        now = timezone.localtime(timezone.now()).time() # Get local time
        return self.opening_time <= now <= self.closing_time and self.is_active

# class RestaurantTags(models.Model):
#     restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='tags')

class MenuCategory(models.Model): # Renamed from Category, specific to menu items
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='menu_categories')
    name = models.CharField(max_length=100) # E.g., "Appetizers", "Main Courses", "Drinks", "Desserts"
    description = models.TextField(blank=True, null=True)
    display_order = models.PositiveSmallIntegerField(default=0) # To order categories on menu

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('restaurant', 'name') # A restaurant can't have two categories with the same name

    def __str__(self):
        return f"{self.restaurant.restaurant_name} - {self.name}"

class MenuItem(models.Model): # Renamed from Product
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='menu_items')
    category = models.ForeignKey(MenuCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='items')
    name = models.CharField(max_length=255) # E.g., "Jollof Rice with Chicken"
    description = models.TextField(blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to='menu_item_images/', null=True, blank=True) # Specific food image
    is_available = models.BooleanField(default=True) # Can be marked out of stock by restaurant
    preparation_time_minutes = models.PositiveSmallIntegerField(null=True, blank=True) # Estimate for item prep

    # Dietary/Preference flags (common for food)
    is_vegetarian = models.BooleanField(default=False)
    is_vegan = models.BooleanField(default=False)
    is_gluten_free = models.BooleanField(default=False)
    is_spicy = models.BooleanField(default=False) # Or a spice level enum/choice

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.restaurant.restaurant_name} - {self.name}"

class MenuItemOption(models.Model): # e.g., size, spice level, add-ons
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name='options')
    name = models.CharField(max_length=100) # e.g., "Size", "Additions", "Spice Level"
    is_required = models.BooleanField(default=False) # Is this option mandatory?
    allow_multiple_choices = models.BooleanField(default=False) # Can select multiple (e.g., multiple toppings)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    def __str__(self):
        return f"{self.menu_item.name} - {self.name}"

class OptionChoice(models.Model): # e.g., "Small", "Medium", "Large" for "Size"; "Extra Cheese", "Pepperoni"
    option = models.ForeignKey(MenuItemOption, on_delete=models.CASCADE, related_name='choices')
    name = models.CharField(max_length=100)
    price_impact = models.DecimalField(max_digits=10, decimal_places=2, default=0.00) # extra cost for this choice
    is_default = models.BooleanField(default=False) # Auto-selected if not required

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.option.name}: {self.name} (+{self.price_impact})"