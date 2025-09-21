# Delivery App Management Commands

This document provides reference information for all custom Django management commands available in the Delivery App backend.

## Transaction Commands

### Configure Restaurant Payout

Sets up a Paystack transfer recipient for a restaurant to enable payouts.

```bash
python manage.py configure_restaurant_payout <restaurant_id> <account_number> <bank_code> [--force]
```

**Arguments:**
- `restaurant_id` - ID of the restaurant to configure
- `account_number` - Bank account number
- `bank_code` - Bank code (e.g., '057' for Zenith Bank)
- `--force` - Optional flag to update without confirmation if recipient code already exists

**Example:**
```bash
python manage.py configure_restaurant_payout 1 1234567890 057
```

**What it does:**
1. Validates that the restaurant exists
2. Warns if the restaurant already has a Paystack recipient code (unless --force is used)
3. Creates a transfer recipient via the Paystack API
4. Updates the restaurant record with the recipient code and bank details
5. Provides confirmation of successful setup

## Restaurant Commands

### Duplicate Menu Items

Copies menu items from one restaurant to multiple restaurants.

```bash
python manage.py duplicate_menu_items --source-restaurant-id <id> --target-restaurant-ids <id1> <id2> [--menu-item-ids <id1> <id2>] [--create-categories]
```

**Arguments:**
- `--source-restaurant-id` - ID of the restaurant to copy items from
- `--target-restaurant-ids` - Space-separated IDs of restaurants to copy items to
- `--menu-item-ids` - (Optional) Specific menu item IDs to copy; if not provided, all items will be copied
- `--create-categories` - (Optional) Flag to create categories in the target restaurants

**Example:**
```bash
# Copy all menu items from restaurant 1 to restaurants 2 and 3
python manage.py duplicate_menu_items --source-restaurant-id 1 --target-restaurant-ids 2 3

# Copy specific menu items from restaurant 1 to restaurant 2
python manage.py duplicate_menu_items --source-restaurant-id 1 --target-restaurant-ids 2 --menu-item-ids 5 6 7
```

**What it does:**
1. Copies menu items with their associated categories (if specified)
2. Duplicates menu item options and option choices
3. Preserves the relationships between these elements
4. Ensures proper attribution to the target restaurants

## Best Practices

- Always back up your database before running commands that modify data
- Test commands in a development environment before using in production
- Use the `--force` flag with caution as it bypasses confirmation prompts
- Verify the results after running commands to ensure data integrity

## Troubleshooting

- If you encounter "Restaurant does not exist" errors, verify the restaurant ID
- For Paystack-related errors, check that your API keys are correctly configured in settings
- If duplicate menu items are not appearing, ensure the target restaurants exist and check for any validation errors