from django.contrib import admin
from .models import Category, Product, Option, OptionChoice, RestaurantMenuExt, RetailInventoryExt

admin.site.register(Category)
admin.site.register(Product)
admin.site.register(Option)
admin.site.register(OptionChoice)
admin.site.register(RestaurantMenuExt)
admin.site.register(RetailInventoryExt)

