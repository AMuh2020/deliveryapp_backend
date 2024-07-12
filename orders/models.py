from django.db import models
from restaurants.models import Restaurant, FoodItem, Addon
# from deliveryapp.system.models import User
from decimal import Decimal#
from .messages import send_push_message
from django.contrib.auth import get_user_model

User = get_user_model()

status_choices = [
    ('pending', 'Pending'), # user placed order
    ('cooking', 'Order being prepared'), # restaurant received order and accepted
    ('delivering', 'Delivering'), # driver assigned
    ('delivered', 'Delivered'), # driver delivered, use code to confirm
    ('completed', 'Completed'), # user confirmed delivery (or code entered)
    ('cancelled', 'User cancelled'), # user cancelled
    ('rejected', 'Rejected'), # restaurant rejected
]


# historical data
class Order(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    # redundancy in case the user gets deleted - implement later
    # user_full_name = models.CharField(max_length=255)

    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='orders')
    # redundancy in case the restaurant gets deleted - implement later
    restaurant_name = models.CharField(max_length=255) # needed for frontend and historical data

    # driver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='deliveries', null=True, blank=True)
    delivery_address = models.CharField(max_length=1000)
    service_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    subtotal = models.DecimalField(max_digits=13, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=13, decimal_places=2, default=0)
    paid = models.BooleanField(default=False)
    status = models.CharField(max_length=255, default='pending', choices=status_choices)
    created_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    # Calculate the total for the order
    def calculate_subtotal(self):
        total = 0
        for order_item in self.order_items.all():
            total += order_item.order_item_total
        return total
    
    def calculate_total(self):
        total = self.subtotal + Decimal(self.service_fee) + Decimal(self.delivery_fee)
        return total

    def __str__(self):
        return f'{self.id} - {self.user.first_name} - {self.restaurant.name} - {self.status}'
    
    def save(self, *args, **kwargs):
        if self.pk:  # Check if this is an update
            old_order = Order.objects.get(pk=self.pk)
            if old_order.status != self.status:  # Check if the status has changed
                self.on_status_change()  # Call the function when status changes
        super(Order, self).save(*args, **kwargs)  # Call the "real" save method.

    def on_status_change(self):
        # Define what you want to do when the status changes
        print(f"Status changed for order {self.pk}")
        send_push_message({
            'type': 'order_status_update',
            'title': 'Order Status Update',
            'status': f'{self.status}'
        }, self.user.fcm_token)
    
class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='order_items')
    food_item = models.ForeignKey(FoodItem, on_delete=models.CASCADE, related_name='order_items')
    # this is the price of the food item + the price of the addons
    order_item_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    quantity = models.IntegerField(default=1)
    addons = models.ManyToManyField(Addon, blank=True)  # Store a list of addon names
    created_at = models.DateTimeField(auto_now_add=True)

    # Calculate the subtotal for the order item
    def calculate_order_item_total(self):
        # Start with the price of the food item
        subtotal = self.food_item.price * self.quantity

        # Add the price of each addon
        for addon in self.addons.all():
            subtotal += addon.price * self.quantity
            # print(subtotal)
        
        # Return the calculated subtotal
        return subtotal

    def __str__(self):
        return f'{self.order.user.first_name} - {self.food_item.name} - {self.quantity}'