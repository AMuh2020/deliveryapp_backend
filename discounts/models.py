from django.db import models

# Create your models here.
class Discount(models.Model):
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True, null=True)

    # Discount type
    is_percentage = models.BooleanField(default=True)  # True for percentage discount, False for fixed amount
    value = models.DecimalField(max_digits=10, decimal_places=2)  # e.g. 10.00 for 10% or $10.00
    
    # conditions for discount
    min_order_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    # validity period
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()

    # usage limits
    usage_limit = models.PositiveIntegerField(default=1)
    used_count = models.PositiveIntegerField(default=0)

    # future rules
    # once_per_user = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"<Discount {self.code}: {str(self.value) + ("%") if self.is_percentage else "$" + str(self.value)}> - start: {self.start_date}, end: {self.end_date}>"
    

# TODO: discount used table, uncomment later 
# class DiscountUsed(models.Model):
#     discount = models.ForeignKey(Discount, on_delete=models.CASCADE)
#     user = models.ForeignKey('users.CustomUser', on_delete=models.CASCADE)
#     order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, null=True, blank=True)
#     used_at = models.DateTimeField(auto_now_add=True)

#     # class Meta:
#     #     unique_together = ('discount', 'user')  # Ensure a discount can only be used once per user

#     def __str__(self):
#         return f"<DiscountUsed {self.discount.code} for User {self.user.id} at {self.used_at}>"