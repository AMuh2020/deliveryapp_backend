# Bulk Menu Item Duplication

This feature allows you to duplicate menu items from one restaurant to multiple restaurants, useful for restaurant chains or franchises that want to maintain consistent menus across branches.

## Available Methods

### 1. Django Management Command

The most flexible way to duplicate menu items:

```bash
# Duplicate all menu items from restaurant 1 to restaurants 2, 3, and 4
python manage.py duplicate_menu_items --source-restaurant-id 1 --target-restaurant-ids 2 3 4 --create-categories

# Duplicate specific menu items only
python manage.py duplicate_menu_items --source-restaurant-id 1 --target-restaurant-ids 2 3 --menu-item-ids 10 11 12
```

**Options:**
- `--source-restaurant-id`: ID of the restaurant to copy from (required)
- `--target-restaurant-ids`: Space-separated list of restaurant IDs to copy to (required)
- `--menu-item-ids`: Specific menu item IDs to copy (optional, copies all if not specified)
- `--create-categories`: Create missing menu categories in target restaurants

### 2. Django Admin Interface

1. Go to the Django Admin → Restaurants
2. Select a restaurant from the list
3. Click "Duplicate menu to other restaurants" action
4. Or click the restaurant name and use the "Duplicate Menu" button
5. Select target restaurants and menu items in the interface
6. Click "Duplicate Menu Items"

### 3. API Endpoint (Admin Only)

**Endpoint:** `POST /api/restaurants/{restaurant_id}/duplicate-menu/`

**Headers:**
```
Authorization: Token <admin_token>
Content-Type: application/json
```

**Request Body:**
```json
{
    "target_restaurant_ids": [2, 3, 4],
    "menu_item_ids": [10, 11, 12],  // Optional - leave empty to copy all
    "create_categories": true
}
```

**Response:**
```json
{
    "status": "success",
    "message": "Successfully duplicated 15 menu items to 3 restaurants",
    "results": {
        "Restaurant Branch A": {
            "created": 5,
            "restaurant_id": 2
        },
        "Restaurant Branch B": {
            "created": 5,
            "restaurant_id": 3
        },
        "Restaurant Branch C": {
            "created": 5,
            "restaurant_id": 4
        }
    }
}
```

### 4. Python Code (Programmatic)

```python
from restaurants.utils import duplicate_menu_items_to_restaurants, duplicate_menu_to_restaurant_chain
from restaurants.models import Restaurant

# Method 1: Specific restaurants
source = Restaurant.objects.get(id=1)
targets = Restaurant.objects.filter(id__in=[2, 3, 4])

results = duplicate_menu_items_to_restaurants(
    source_restaurant=source,
    target_restaurants=targets,
    menu_item_ids=None,  # Copy all items
    create_categories=True
)

# Method 2: Restaurant chain (by name pattern)
results = duplicate_menu_to_restaurant_chain(
    source_restaurant=source,
    restaurant_name_pattern="McDonald's",  # Will copy to all restaurants with "McDonald's" in name
    menu_item_ids=[10, 11, 12]  # Optional specific items
)
```

## What Gets Duplicated

- ✅ Menu items (all properties except images)
- ✅ Menu categories (if enabled)
- ✅ Menu item options
- ✅ Option choices
- ✅ Pricing and availability settings
- ✅ Dietary preferences (vegetarian, vegan, etc.)
- ❌ Images (not copied to avoid file system issues)

## Important Notes

1. **Duplicate Prevention**: Items with the same name won't be duplicated to avoid conflicts
2. **Default Address Handling**: If default categories don't exist, they're created automatically
3. **Transaction Safety**: All operations are wrapped in database transactions
4. **Admin Only**: API endpoints require admin permissions for security
5. **Batch Processing**: Efficient bulk operations to handle large menus

## Use Cases

- **Restaurant Chains**: Maintain consistent menus across all branches
- **Franchise Management**: Deploy new menu items to all franchise locations
- **Seasonal Updates**: Roll out seasonal items to multiple locations
- **Menu Standardization**: Ensure all locations have the same offerings

## Error Handling

The system gracefully handles:
- Missing restaurants
- Duplicate item names
- Missing categories
- Database errors
- Partial failures (some restaurants succeed, others fail)

## Performance Considerations

- Uses `select_related` and `prefetch_related` for efficient database queries
- Bulk operations to minimize database hits
- Transaction management for data consistency
- Progress reporting for large operations
