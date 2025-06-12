from django.db import models
from users.models import CustomUser, DriverProfile, CustomerProfile

class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='category_images/', null=True, blank=True)

class BusinessCategory(models.Model):
    business = models.ForeignKey(BusinessProfile, on_delete=models.CASCADE)
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    # This acts as a link between a business and the general categories they offer

class Product(models.Model):
    business = models.ForeignKey(BusinessProfile, on_delete=models.CASCADE, related_name='products')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to='product_images/', null=True, blank=True)
    is_available = models.BooleanField(default=True)
    # For food: dietary restrictions, ingredients etc.

class ProductOption(models.Model): # e.g., size, spice level
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='options')
    name = models.CharField(max_length=100) # e.g., "Size", "Spice Level"
    is_required = models.BooleanField(default=False)

class OptionChoice(models.Model): # e.g., "Small", "Medium", "Large" for "Size"
    option = models.ForeignKey(ProductOption, on_delete=models.CASCADE, related_name='choices')
    name = models.CharField(max_length=100)
    price_impact = models.DecimalField(max_digits=10, decimal_places=2, default=0.00) # extra cost for this choice