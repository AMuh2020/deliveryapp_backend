from django.db import transaction
from .models import Restaurant, MenuItem, MenuCategory, MenuItemOption, OptionChoice


def duplicate_menu_items_to_restaurants(source_restaurant, target_restaurants, menu_item_ids=None, create_categories=True):
    """
    Utility function to duplicate menu items from one restaurant to multiple restaurants.
    
    Args:
        source_restaurant: Restaurant instance to copy from
        target_restaurants: List or QuerySet of Restaurant instances to copy to
        menu_item_ids: List of specific menu item IDs to copy (if None, all items are copied)
        create_categories: Boolean, whether to create missing categories in target restaurants
    
    Returns:
        dict: Summary of the duplication process
    """
    results = {
        'total_created': 0,
        'per_restaurant': {},
        'errors': []
    }

    try:
        # Get menu items to copy
        if menu_item_ids:
            menu_items = MenuItem.objects.filter(
                restaurant=source_restaurant,
                id__in=menu_item_ids
            ).select_related('category').prefetch_related('options__choices')
        else:
            menu_items = MenuItem.objects.filter(
                restaurant=source_restaurant
            ).select_related('category').prefetch_related('options__choices')

        if not menu_items.exists():
            results['errors'].append("No menu items found to copy")
            return results

        with transaction.atomic():
            for target_restaurant in target_restaurants:
                try:
                    created_count = _duplicate_items_to_single_restaurant(
                        menu_items, target_restaurant, create_categories
                    )
                    results['per_restaurant'][target_restaurant.name] = {
                        'created': created_count,
                        'restaurant_id': target_restaurant.id
                    }
                    results['total_created'] += created_count
                except Exception as e:
                    error_msg = f"Error copying to {target_restaurant.name}: {str(e)}"
                    results['errors'].append(error_msg)

    except Exception as e:
        results['errors'].append(f"General error: {str(e)}")

    return results


def _duplicate_items_to_single_restaurant(menu_items, target_restaurant, create_categories):
    """Helper function to duplicate menu items to a single restaurant"""
    created_count = 0
    category_mapping = {}

    for item in menu_items:
        # Handle category mapping
        target_category = None
        if item.category:
            if item.category.id not in category_mapping:
                # Try to find existing category with same name
                existing_category = MenuCategory.objects.filter(
                    restaurant=target_restaurant,
                    name=item.category.name
                ).first()

                if existing_category:
                    category_mapping[item.category.id] = existing_category
                elif create_categories:
                    # Create new category
                    new_category = MenuCategory.objects.create(
                        restaurant=target_restaurant,
                        name=item.category.name,
                        description=item.category.description,
                        display_order=item.category.display_order
                    )
                    category_mapping[item.category.id] = new_category
                else:
                    category_mapping[item.category.id] = None

            target_category = category_mapping[item.category.id]

        # Check if item already exists (by name) to avoid duplicates
        existing_item = MenuItem.objects.filter(
            restaurant=target_restaurant,
            name=item.name
        ).first()

        if existing_item:
            continue  # Skip existing items

        # Create new menu item
        new_item = MenuItem.objects.create(
            restaurant=target_restaurant,
            category=target_category,
            name=item.name,
            description=item.description,
            price=item.price,
            # Note: image is not copied to avoid file system issues
            is_available=item.is_available,
            preparation_time_minutes=item.preparation_time_minutes,
            is_vegetarian=item.is_vegetarian,
            is_vegan=item.is_vegan,
            is_gluten_free=item.is_gluten_free,
            is_spicy=item.is_spicy
        )

        # Duplicate options and choices
        for option in item.options.all():
            new_option = MenuItemOption.objects.create(
                menu_item=new_item,
                name=option.name,
                description=option.description,
                is_required=option.is_required,
                allow_multiple_choices=option.allow_multiple_choices,
                display_order=option.display_order,
                min_choices=option.min_choices,
                max_choices=option.max_choices
            )

            # Duplicate choices
            for choice in option.choices.all():
                OptionChoice.objects.create(
                    option=new_option,
                    name=choice.name,
                    price_modifier=choice.price_modifier,
                    is_default=choice.is_default
                )

        created_count += 1

    return created_count


def get_restaurants_by_name_pattern(name_pattern):
    """
    Helper function to find restaurants by name pattern.
    Useful for finding all branches of a restaurant chain.
    """
    return Restaurant.objects.filter(name__icontains=name_pattern)


def duplicate_menu_to_restaurant_chain(source_restaurant, restaurant_name_pattern, menu_item_ids=None):
    """
    Convenience function to duplicate menu items to all restaurants matching a name pattern.
    
    Args:
        source_restaurant: Restaurant instance to copy from
        restaurant_name_pattern: String pattern to match restaurant names
        menu_item_ids: List of specific menu item IDs to copy (optional)
    
    Returns:
        dict: Summary of the duplication process
    """
    target_restaurants = get_restaurants_by_name_pattern(restaurant_name_pattern)
    # Exclude the source restaurant from targets
    target_restaurants = target_restaurants.exclude(id=source_restaurant.id)
    
    return duplicate_menu_items_to_restaurants(
        source_restaurant=source_restaurant,
        target_restaurants=target_restaurants,
        menu_item_ids=menu_item_ids,
        create_categories=True
    )
