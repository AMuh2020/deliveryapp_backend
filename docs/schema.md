# Gbewa Multi-Vertical Backend Schema

This document outlines the final database schema for the multi-vertical platform (Food, Grocery, Pharmacy, Retail).

## Base Tables

### `Business`
Core business information shared across all verticals.

| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `INT` (PK) | Unique identifier |
| `name` | `VARCHAR(255)` | Business name |
| `description` | `TEXT` | Detailed description |
| `business_type` | `ENUM` | `RESTAURANT`, `RETAIL`, `PHARMACY` |
| `logo` | `IMAGE` | URL to logo image |
| `banner_image` | `IMAGE` | URL to banner image |
| `address` | `FK` | Reference to `locations.Address` (GIS Point) |
| `phone_number` | `VARCHAR(20)` | Contact phone |
| `delivery_fee` | `DECIMAL(6,2)` | Standard delivery fee |
| `avg_delivery_time`| `INT` | Estimated delivery time in minutes |
| `is_active` | `BOOLEAN` | Platform visibility status |
| `is_open` | `BOOLEAN` | Current operational status |
| `rating` | `DECIMAL(3,2)` | Average rating (0.00 to 5.00) |
| `review_count` | `INT` | Total number of reviews |

### `Product`
Core product information shared across all categories.

| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `INT` (PK) | Unique identifier |
| `business` | `FK` | Reference to `Business.id` |
| `category` | `FK` | Reference to `catalog.Category.id` |
| `name` | `VARCHAR(255)` | Product name |
| `description` | `TEXT` | Product description |
| `image` | `IMAGE` | URL to product image |
| `price` | `DECIMAL(10,2)` | Standard price |
| `discount_price` | `DECIMAL(10,2)` | Promotional price (if any) |
| `product_type` | `ENUM` | `FOOD`, `RETAIL_ITEM` |
| `is_available` | `BOOLEAN` | Stock availability status |
| `rating` | `DECIMAL(3,2)` | Average product rating |
| `review_count` | `INT` | Total number of reviews |

---

## Extension Tables (1:1 Relationships)

### `Restaurant_Profile`
Specific to `business_type = RESTAURANT`.

| Column | Type | Description |
| :--- | :--- | :--- |
| `business_id` | `INT` (PK, FK) | Reference to `Business.id` |
| `opening_time` | `TIME` | Daily opening time |
| `closing_time` | `TIME` | Daily closing time |
| `cuisine_types` | `MTM` | Link to many `Cuisine` tags |

### `Retail_Profile`
Specific to `business_type = RETAIL` or `PHARMACY`.

| Column | Type | Description |
| :--- | :--- | :--- |
| `business_id` | `INT` (PK, FK) | Reference to `Business.id` |
| `click_and_collect` | `BOOLEAN` | Supports in-store pickup |
| `return_policy` | `TEXT` | Overview of returns |
| `delivery_notes` | `TEXT` | Specific instructions for retail delivery |

### `Restaurant_Menu_Ext`
Specific to `product_type = FOOD`.

| Column | Type | Description |
| :--- | :--- | :--- |
| `product_id` | `INT` (PK, FK) | Reference to `Product.id` |
| `preparation_time` | `INT` | Preparation time in minutes |
| `is_vegetarian` | `BOOLEAN` | Dietary flag |
| `is_vegan` | `BOOLEAN` | Dietary flag |
| `is_spicy` | `BOOLEAN` | Dietary flag |
| `options` | `MTM` | Link to `Option` (e.g., extra cheese) |

### `Retail_Inventory_Ext`
Specific to `product_type = RETAIL_ITEM`.

| Column | Type | Description |
| :--- | :--- | :--- |
| `product_id` | `INT` (PK, FK) | Reference to `Product.id` |
| `sku` | `VARCHAR(50)` | Stock Keeping Unit |
| `barcode` | `VARCHAR(100)` | EAN/UPC barcode |
| `stock_quantity` | `INT` | Current inventory level |
| `unit_measure` | `VARCHAR(50)` | e.g., `1kg`, `500ml`, `Pack` |
| `refrigerated` | `BOOLEAN` | Cold chain requirement flag |
| `req_prescription` | `BOOLEAN` | For Pharmacy items |

---

## Variants & Options

### `Option` / `OptionChoice`
Handles product modifiers (Toppings, Sizes, Additions).

| Model | Relationship | Description |
| :--- | :--- | :--- |
| `Option` | ManyToMany (via Ext) | "Size", "Additions", "Spice Level" |
| `OptionChoice` | `Option` (FK) | "Small", "Regular", "Large" (with price +/-) |

---

## Users & Profiles

### `CustomUser`
Extended Django user model.

| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Unique identifier |
| `user_type` | `ENUM` | `CUSTOMER`, `DRIVER`, `BUSINESS_STAFF`, `ADMIN` |
| `phone_number`| `VARCHAR(15)` | Unique contact number |
| `email` | `VARCHAR(255)`| User email |
| `fcm_token` | `VARCHAR(255)`| For push notifications |
| `is_test_user`| `BOOLEAN` | Flag for sandbox testing |

### `Customer_Profile`
| Column | Type | Description |
| :--- | :--- | :--- |
| `user_id` | `UUID` (PK, FK)| Link to `CustomUser.id` |

### `Driver_Profile`
| Column | Type | Description |
| :--- | :--- | :--- |
| `user_id` | `UUID` (PK, FK)| Link to `CustomUser.id` |
| `license_num` | `VARCHAR(50)` | Driver license number |
| `vehicle_type`| `VARCHAR(50)` | e.g., "Bike", "Car" |
| `driver_status`| `ENUM` | `OFFLINE`, `AVAILABLE`, `ON_ORDER_ASSIGN` |
| `current_loc` | `POINT` (GIS) | Last known GPS position |

### `Business_Staff_Profile`
| Column | Type | Description |
| :--- | :--- | :--- |
| `user_id` | `UUID` (PK, FK)| Link to `CustomUser.id` |
| `business_id` | `INT` (FK) | Link to `Business.id` |
| `role` | `ENUM` | `STAFF`, `MANAGER` |

---

## Locations

### `Address`
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `INT` (PK) | Unique identifier |
| `user_id` | `UUID` (FK) | Optional link to `CustomUser.id` |
| `street_addr` | `VARCHAR(255)`| Full street address |
| `city` | `VARCHAR(100)`| City |
| `location` | `POINT` (GIS) | Geometric point (Lat/Long) |
| `is_default` | `BOOLEAN` | Default address flag |

---

## Orders

### `Order`
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `INT` (PK) | Unique identifier |
| `customer_id` | `UUID` (FK) | Link to `CustomerProfile` |
| `business_id` | `INT` (FK) | Link to `Business` |
| `driver_id` | `UUID` (FK) | Link to `DriverProfile` |
| `addr_id` | `INT` (FK) | Link to `Address` |
| `status` | `ENUM` | `PENDING`, `ACCEPTED`, `PAID`, `DELIVERED`, etc. |
| `total_amount` | `DECIMAL(10,2)`| Total order price |
| `delivery_fee` | `DECIMAL(6,2)` | Fee paid to driver |
| `discount_id` | `INT` (FK) | Link to `Discount` |

### `Order_Item`
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `INT` (PK) | Unique identifier |
| `order_id` | `INT` (FK) | Link to `Order.id` |
| `product_id` | `INT` (FK) | Link to `Product.id` |
| `quantity` | `INT` | Number of items |
| `unit_price` | `DECIMAL(10,2)`| Price at time of order |

---

## Discounts & Reviews

### `Discount`
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `INT` (PK) | Unique identifier |
| `code` | `VARCHAR(50)` | Promotional code |
| `value` | `DECIMAL(10,2)`| Discount amount or % |
| `is_percentage`| `BOOLEAN` | Type of discount |
| `is_active` | `BOOLEAN` | Current validity |

### `Review`
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `INT` (PK) | Unique identifier |
| `business_id` | `INT` (FK) | Link to `Business` |
| `customer_id` | `UUID` (FK) | Link to `CustomerProfile` |
| `order_id` | `INT` (FK) | Link to `Order` |
| `rating` | `INT` | 1-5 score |
| `comment` | `TEXT` | Optional feedback |

---

## Transactions

### `Transaction`
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Unique identifier (uuid7) |
| `order_id` | `INT` (FK) | Link to `Order.id` |
| `type` | `ENUM` | `CUSTOMER_PAYMENT`, `DRIVER_PAYOUT`, etc. |
| `amount` | `DECIMAL(10,2)`| Monetary value |
| `status` | `ENUM` | `PENDING`, `COMPLETED`, `FAILED`, etc. |
| `psp_ref` | `VARCHAR(255)`| Reference from Paystack/Gateway |
