from django.contrib import admin
from django.core.exceptions import ValidationError
from .models import Restaurant, MenuItem, MenuCategory, MenuItemOption, OptionChoice, Cuisine

admin.site.register(Restaurant)
admin.site.register(MenuCategory)
admin.site.register(MenuItem)
admin.site.register(MenuItemOption)
admin.site.register(OptionChoice)
admin.site.register(Cuisine)