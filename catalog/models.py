from django.db import models
from businesses.models import Business

class Category(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='categories')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='category_images/', null=True, blank=True)

    def __str__(self):
        return f"{self.name} ({self.business.name})"

class Option(models.Model):
    ...
    name = models.CharField(max_length=100) # e.g., "Size", "Additions", "Spice Level"
    description = models.TextField(blank=True, null=True)
    is_required = models.BooleanField(default=False)
    allow_multiple_choices = models.BooleanField(default=False)
    min_choices = models.PositiveSmallIntegerField(default=1)
    max_choices = models.PositiveSmallIntegerField(default=1)

    def __str__(self):
        return self.name

class OptionChoice(models.Model):
    option = models.ForeignKey(Option, on_delete=models.CASCADE, related_name='choices')
    name = models.CharField(max_length=100)
    price_modifier = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    is_default = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.option.name}: {self.name} (+{self.price_modifier})"

class Product(models.Model):
    PRODUCT_TYPE_CHOICES = [
        ('FOOD', 'Food Item'),
        ('RETAIL_ITEM', 'Retail Item'),
    ]
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='products')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='products')
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='product_images/', null=True, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_available = models.BooleanField(default=True)
    product_type = models.CharField(max_length=20, choices=PRODUCT_TYPE_CHOICES)

    # Performance and Discovery
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.00)
    review_count = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.business.name})"

class RestaurantMenuExt(models.Model):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='restaurant_ext')
    preparation_time = models.IntegerField(help_text="Estimated preparation time in minutes", null=True, blank=True)
    is_vegetarian = models.BooleanField(default=False)
    is_vegan = models.BooleanField(default=False)
    is_spicy = models.BooleanField(default=False)
    options = models.ManyToManyField(Option, related_name='restaurant_items', blank=True)

    def __str__(self):
        return f"Restaurant Extension for {self.product.name}"

class RetailInventoryExt(models.Model):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='retail_ext')
    sku = models.CharField(max_length=50, unique=True, null=True, blank=True)
    stock_quantity = models.IntegerField(default=0)
    unit_measure = models.CharField(max_length=50, blank=True, null=True, help_text='e.g., "1kg", "500ml", "Pack"')
    barcode = models.CharField(max_length=100, unique=True, null=True, blank=True)
    requires_prescription = models.BooleanField(default=False)
    refrigerated = models.BooleanField(default=False, help_text="Cold chain requirement flag")

    def __str__(self):
        return f"Retail Extension for {self.product.name}"
