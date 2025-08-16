from django.contrib import admin
from .models import Order, OrderItem, OrderItemOption, OrderItemChoices, DriverOrderAssignment

# Register your models here.

admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(OrderItemOption)
admin.site.register(OrderItemChoices)
admin.site.register(DriverOrderAssignment)