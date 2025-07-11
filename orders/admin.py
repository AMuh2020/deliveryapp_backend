from django.contrib import admin
from .models import Order, OrderItem, OrderItemOption, OrderItemChoices

# Register your models here.

admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(OrderItemOption)
admin.site.register(OrderItemChoices)