from django.core.management.base import BaseCommand, CommandError
from restaurants.models import Restaurant, MenuItem, MenuCategory, MenuItemOption, OptionChoice
from django.db import transaction


class Command(BaseCommand):
    help = 'Duplicate menu items from one restaurant to multiple restaurants'

    def add_arguments(self, parser):
        parser.add_argument(
            '--source-restaurant-id',
            type=int,
            required=True,
            help='ID of the source restaurant to copy items from'
        )
        parser.add_argument(
            '--target-restaurant-ids',
            nargs='+',
            type=int,
            required=True,
            help='IDs of target restaurants to copy items to (space-separated)'
        )
        parser.add_argument(
            '--menu-item-ids',
            nargs='*',
            type=int,
            help='Specific menu item IDs to copy (if not provided, all items will be copied)'
        )
        parser.add_argument(
            '--create-categories',
            action='store_true',
            help='Also create menu categories if they don\'t exist in target restaurants'
        )

    def handle(self, *args, **options):
        source_restaurant_id = options['source_restaurant_id']
        target_restaurant_ids = options['target_restaurant_ids']
        menu_item_ids = options.get('menu_item_ids')
        create_categories = options.get('create_categories', False)

        try:
            # Get source restaurant
            source_restaurant = Restaurant.objects.get(id=source_restaurant_id)
            self.stdout.write(f"Source restaurant: {source_restaurant.name}")

            # Get target restaurants
            target_restaurants = Restaurant.objects.filter(id__in=target_restaurant_ids)
            if len(target_restaurants) != len(target_restaurant_ids):
                missing_ids = set(target_restaurant_ids) - set(target_restaurants.values_list('id', flat=True))
                raise CommandError(f"Restaurant(s) with ID(s) {missing_ids} not found")

            self.stdout.write(f"Target restaurants: {', '.join([r.name for r in target_restaurants])}")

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
                raise CommandError("No menu items found to copy")

            self.stdout.write(f"Found {menu_items.count()} menu items to copy")

            # Start the duplication process
            with transaction.atomic():
                total_created = 0
                for target_restaurant in target_restaurants:
                    created_count = self._duplicate_items_to_restaurant(
                        menu_items, target_restaurant, create_categories
                    )
                    total_created += created_count
                    self.stdout.write(
                        f"Created {created_count} menu items for {target_restaurant.name}"
                    )

            self.stdout.write(
                self.style.SUCCESS(
                    f"Successfully duplicated {total_created} menu items across {len(target_restaurants)} restaurants"
                )
            )

        except Restaurant.DoesNotExist:
            raise CommandError(f"Source restaurant with ID {source_restaurant_id} not found")
        except Exception as e:
            raise CommandError(f"Error during duplication: {str(e)}")

    def _duplicate_items_to_restaurant(self, menu_items, target_restaurant, create_categories):
        """Duplicate menu items to a specific target restaurant"""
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
                        self.stdout.write(f"  Created category: {new_category.name}")
                    else:
                        category_mapping[item.category.id] = None

                target_category = category_mapping[item.category.id]

            # Check if item already exists (by name) to avoid duplicates
            existing_item = MenuItem.objects.filter(
                restaurant=target_restaurant,
                name=item.name
            ).first()

            if existing_item:
                self.stdout.write(f"  Skipped existing item: {item.name}")
                continue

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
            self.stdout.write(f"  Created: {new_item.name}")

        return created_count
