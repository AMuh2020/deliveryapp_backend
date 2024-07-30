from django.db import models
from django.core.exceptions import ValidationError

# Create your models here.
class Restaurant(models.Model):
    name = models.CharField(max_length=100)
    address = models.CharField(max_length=300)
    phone = models.CharField(max_length=100)
    email = models.EmailField(max_length=100)
    description = models.TextField()
    logo = models.ImageField(upload_to='logos/', blank=True, null=True)
    image = models.ImageField(upload_to='restaurant/', blank=True, null=True)
    # restaurant_handle_delivery = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

# category model will store the category of food items
class Category(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='categories')
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

class FoodItem(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='food_items')
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='food_items', blank=True, null=True)
    amount_in_stock = models.IntegerField(default=0)
    name = models.CharField(max_length=100)
    description = models.TextField()
    price = models.DecimalField(max_digits=6, decimal_places=2)
    image = models.ImageField(upload_to='food_items/', blank=True, null=True)  # Optional, based on your requirements
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        if self.category and self.category.restaurant != self.restaurant:
            raise ValidationError("Category does not belong to the same restaurant as the food item.")
        super().save(*args, **kwargs)

class Addon(models.Model):
    food_item = models.ForeignKey(FoodItem, on_delete=models.CASCADE, related_name='addons')
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=6, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
    

# Order model will store the order details


# OrderItem model will store the food items in the order
# class OrderItem(models.Model):
#     order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='order_items')
#     food_item = models.ForeignKey(FoodItem, on_delete=models.CASCADE, related_name='order_items')
#     addon = models.ForeignKey(Addon, on_delete=models.SET_NULL, null=True, blank=True)
#     subtotal = models.DecimalField(max_digits=6, decimal_places=2)
#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)

#     def __str__(self):
#         return f'{self.order.user.name} - {self.food_item.name} - {self.quantity}'

class Rating(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='ratings')
    rating = models.IntegerField() # out of 5
    review = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.restaurant.name} - {self.rating}'
    
# create model for addon category
#  will have type of addon like 'size', 'topping', 'sauce', 'spice', 'drink', 'side'
# add either 'single' or 'multiple' selection