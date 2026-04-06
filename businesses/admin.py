from django.contrib import admin
from .models import Business, RestaurantProfile, RetailProfile, RetailCategory, Cuisine

admin.site.register(Business)
admin.site.register(RestaurantProfile)
admin.site.register(RetailProfile)
admin.site.register(RetailCategory)
admin.site.register(Cuisine)

