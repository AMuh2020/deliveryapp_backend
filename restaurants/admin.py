from django.contrib import admin
from django.core.exceptions import ValidationError
from django.contrib.admin import helpers
from django.template.response import TemplateResponse
from django.shortcuts import redirect
from django.contrib import messages
from django.urls import path, reverse
from django.utils.html import format_html
from .models import Restaurant, MenuItem, MenuCategory, MenuItemOption, OptionChoice, Cuisine
from .utils import duplicate_menu_items_to_restaurants


class MenuItemInline(admin.TabularInline):
    model = MenuItem
    extra = 0
    fields = ('name', 'price', 'is_available', 'category')
    readonly_fields = ('created_at', 'updated_at')


class MenuCategoryInline(admin.TabularInline):
    model = MenuCategory
    extra = 0
    fields = ('name', 'display_order')


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ('id','name', 'phone_number', 'is_active', 'average_delivery_time_minutes', 'menu_items_count')
    list_filter = ('is_active', 'cuisines', 'is_test_restaurant')
    search_fields = ('name', 'phone_number', 'email')
    filter_horizontal = ('cuisines',)
    inlines = [MenuCategoryInline, MenuItemInline]
    
    actions = ['duplicate_menu_to_restaurants']
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                '<int:restaurant_id>/duplicate-menu/',
                self.admin_site.admin_view(self.duplicate_menu_view),
                name='restaurants_restaurant_duplicate_menu',
            ),
        ]
        return custom_urls + urls
    
    def menu_items_count(self, obj):
        return obj.menu_items.count()
    menu_items_count.short_description = 'Menu Items'
    
    def duplicate_menu_to_restaurants(self, request, queryset):
        """Admin action to duplicate menu items from selected restaurants"""
        if len(queryset) != 1:
            messages.error(request, "Please select exactly one restaurant as the source.")
            return
        
        source_restaurant = queryset.first()
        return redirect('admin:restaurants_restaurant_duplicate_menu', restaurant_id=source_restaurant.id)
    
    duplicate_menu_to_restaurants.short_description = "Duplicate menu to other restaurants"
    
    def duplicate_menu_view(self, request, restaurant_id):
        """Custom admin view for menu duplication"""
        try:
            source_restaurant = Restaurant.objects.get(id=restaurant_id)
        except Restaurant.DoesNotExist:
            messages.error(request, "Source restaurant not found.")
            return redirect('admin:restaurants_restaurant_changelist')
        
        if request.method == 'POST':
            target_restaurant_ids = request.POST.getlist('target_restaurants')
            menu_item_ids = request.POST.getlist('menu_items')
            create_categories = request.POST.get('create_categories') == 'on'
            
            if not target_restaurant_ids:
                messages.error(request, "Please select at least one target restaurant.")
            else:
                target_restaurants = Restaurant.objects.filter(id__in=target_restaurant_ids)
                
                # Perform the duplication
                results = duplicate_menu_items_to_restaurants(
                    source_restaurant=source_restaurant,
                    target_restaurants=target_restaurants,
                    menu_item_ids=menu_item_ids if menu_item_ids else None,
                    create_categories=create_categories
                )
                
                if results['errors']:
                    for error in results['errors']:
                        messages.error(request, error)
                else:
                    success_msg = f"Successfully duplicated {results['total_created']} menu items to {len(target_restaurants)} restaurants."
                    messages.success(request, success_msg)
                
                return redirect('admin:restaurants_restaurant_changelist')
        
        # Get data for the template
        context = {
            'title': f'Duplicate Menu from {source_restaurant.name}',
            'source_restaurant': source_restaurant,
            'target_restaurants': Restaurant.objects.exclude(id=source_restaurant.id).order_by('name'),
            'menu_items': source_restaurant.menu_items.all().order_by('category__name', 'name'),
            'opts': self.model._meta,
            'has_view_permission': self.has_view_permission(request),
        }
        
        return TemplateResponse(request, 'admin/restaurants/duplicate_menu.html', context)


@admin.register(MenuCategory)
class MenuCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'restaurant', 'display_order', 'items_count')
    list_filter = ('restaurant',)
    search_fields = ('name', 'restaurant__name')
    ordering = ('restaurant', 'display_order', 'name')
    
    def items_count(self, obj):
        return obj.items.count()
    items_count.short_description = 'Items Count'


class MenuItemOptionInline(admin.TabularInline):
    model = MenuItemOption
    extra = 0


class OptionChoiceInline(admin.TabularInline):
    model = OptionChoice
    extra = 0


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'restaurant', 'category', 'price', 'is_available', 'options_count')
    list_filter = ('restaurant', 'category', 'is_available', 'is_vegetarian', 'is_vegan', 'is_spicy')
    search_fields = ('name', 'restaurant__name', 'description')
    list_editable = ('price', 'is_available')
    inlines = [MenuItemOptionInline]
    
    actions = ['duplicate_to_restaurants']
    
    def options_count(self, obj):
        return obj.options.count()
    options_count.short_description = 'Options'
    
    def duplicate_to_restaurants(self, request, queryset):
        """Admin action to duplicate selected menu items to other restaurants"""
        # This could open a similar interface to select target restaurants
        messages.info(request, f"Selected {queryset.count()} items for duplication. Feature coming soon!")
    
    duplicate_to_restaurants.short_description = "Duplicate selected items to other restaurants"


@admin.register(MenuItemOption)
class MenuItemOptionAdmin(admin.ModelAdmin):
    list_display = ('name', 'menu_item', 'is_required', 'allow_multiple_choices', 'choices_count')
    list_filter = ('is_required', 'allow_multiple_choices')
    search_fields = ('name', 'menu_item__name', 'menu_item__restaurant__name')
    inlines = [OptionChoiceInline]
    
    def choices_count(self, obj):
        return obj.choices.count()
    choices_count.short_description = 'Choices'


@admin.register(OptionChoice)
class OptionChoiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'option', 'price_modifier', 'is_default')
    list_filter = ('is_default',)
    search_fields = ('name', 'option__name', 'option__menu_item__name')
    list_editable = ('price_modifier', 'is_default')


admin.site.register(Cuisine)