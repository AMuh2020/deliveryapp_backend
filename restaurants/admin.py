from django.contrib import admin
from django.core.exceptions import ValidationError
from .models import Restaurant, FoodItem, Addon, Category

class FoodItemAdmin(admin.ModelAdmin):
    list_display = ['name', 'restaurant', 'category', 'price']
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "category":
            if request._obj_ is not None:
                kwargs["queryset"] = Category.objects.filter(restaurant=request._obj_.restaurant)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_form(self, request, obj=None, **kwargs):
        request._obj_ = obj
        return super().get_form(request, obj, **kwargs)

    def save_model(self, request, obj, form, change):
        if obj.category and obj.category.restaurant != obj.restaurant:
            raise ValidationError("Category does not belong to the same restaurant as the food item.")
        super().save_model(request, obj, form, change)

class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'restaurant']


admin.site.register(Restaurant)
admin.site.register(FoodItem, FoodItemAdmin)
admin.site.register(Addon)
admin.site.register(Category, CategoryAdmin)