# Restaurant Staff Management APIs

This document provides comprehensive documentation for the Restaurant Staff Management APIs in the Delivery App backend system.

## Overview

These APIs allow restaurant managers to perform the following operations on staff accounts:
- List all staff accounts for a restaurant
- Add new staff accounts
- View details of specific staff accounts
- Update staff account information
- Delete staff accounts
- Change staff passwords

## Authentication & Authorization

All endpoints require authentication using token authentication. The requesting user must be:
- A restaurant manager for the specific restaurant, OR
- A system admin (superuser)

Regular staff members only have limited access to change their own passwords but cannot manage other staff accounts.

## API Endpoints

### List All Staff Accounts

**Endpoint:** `GET /api/restaurants/{restaurant_id}/staff/`

Retrieves all staff accounts associated with the specified restaurant.

**Permission Required:** Restaurant Manager or Admin

**Response Format:**
```json
[
  {
    "id": "uuid-string",
    "email": "staff@restaurant.com",
    "first_name": "John",
    "last_name": "Doe",
    "restaurant_name": "Restaurant Name",
    "staff_role": "manager",
    "created_at": "2023-09-21T14:30:00Z"
  },
  {
    "id": "uuid-string",
    "email": "staff2@restaurant.com",
    "first_name": "Jane",
    "last_name": "Smith",
    "restaurant_name": "Restaurant Name",
    "staff_role": "staff",
    "created_at": "2023-09-22T10:15:00Z"
  }
]
```

### Add New Staff Account

**Endpoint:** `POST /api/restaurants/{restaurant_id}/staff/`

Creates a new staff account for the specified restaurant.

**Permission Required:** Restaurant Manager or Admin

**Request Body:**
```json
{
  "email": "new.staff@restaurant.com",
  "password": "secure_password",
  "first_name": "New",
  "last_name": "Staff",
  "role": "staff"  // Optional, defaults to 'staff'. Can be 'staff' or 'manager'
}
```

**Response Format:**
```json
{
  "id": "uuid-string",
  "email": "new.staff@restaurant.com",
  "first_name": "New",
  "last_name": "Staff",
  "restaurant_name": "Restaurant Name",
  "staff_role": "staff",
  "created_at": "2023-09-22T15:30:00Z"
}
```

### Get Staff Account Details

**Endpoint:** `GET /api/restaurants/{restaurant_id}/staff/{user_id}/`

Retrieves details of a specific staff account.

**Permission Required:** Restaurant Manager or Admin

**Response Format:**
```json
{
  "id": "uuid-string",
  "email": "staff@restaurant.com",
  "first_name": "John",
  "last_name": "Doe",
  "restaurant_name": "Restaurant Name",
  "staff_role": "manager",
  "created_at": "2023-09-21T14:30:00Z"
}
```

### Update Staff Account

**Endpoint:** `PUT /api/restaurants/{restaurant_id}/staff/{user_id}/`

Updates information for a specific staff account.

**Permission Required:** Restaurant Manager or Admin

**Request Body:**
```json
{
  "first_name": "Updated",
  "last_name": "Name",
  "email": "updated.email@restaurant.com",
  "role": "manager"  // Optional, can be 'staff' or 'manager'
}
```

**Response Format:**
```json
{
  "id": "uuid-string",
  "email": "updated.email@restaurant.com",
  "first_name": "Updated",
  "last_name": "Name",
  "restaurant_name": "Restaurant Name",
  "staff_role": "manager",
  "created_at": "2023-09-21T14:30:00Z"
}
```

### Delete Staff Account

**Endpoint:** `DELETE /api/restaurants/{restaurant_id}/staff/{user_id}/`

Deletes a specific staff account.

**Permission Required:** Restaurant Manager or Admin

**Response:** HTTP 204 No Content (success with no response body)

### Change Staff Password

**Endpoint:** `POST /api/restaurants/{restaurant_id}/staff/{user_id}/change-password/`

Changes the password for a specific staff account.

**Permission Required:** 
- Restaurant Manager or Admin (can change any staff password)
- Regular Staff (can only change their own password)

**Request Body:**
```json
{
  "new_password": "new_secure_password"
}
```

**Response Format:**
```json
{
  "message": "Password changed successfully"
}
```

## Error Responses

All endpoints return appropriate HTTP status codes and error messages:

### 401 Unauthorized
```json
{
  "detail": "Authentication credentials were not provided."
}
```

### 403 Forbidden
```json
{
  "error": "Only restaurant managers can view staff accounts"
}
```
Or
```json
{
  "error": "You do not have permission to manage staff accounts"
}
```

### 404 Not Found
```json
{
  "error": "Staff account not found for this restaurant"
}
```

### 400 Bad Request
```json
{
  "email": ["This field is required."],
  "password": ["This field is required."]
}
```

## Implementation Details

### User Roles

The system supports two types of restaurant staff roles:
- **Manager**: Can perform all staff management operations
- **Staff**: Limited permissions, can only change their own password

### Security Considerations

- Passwords are never returned in API responses
- Authentication is required for all endpoints
- Role-based authorization is enforced at each endpoint
- Staff users can only access their own restaurant's data
- Password changes require separate API calls for better security

## Usage Examples

### Creating a New Staff Account

```bash
curl -X POST \
  https://api.example.com/api/restaurants/123/staff/ \
  -H "Authorization: Token YOUR_AUTH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "chef@restaurant.com",
    "password": "secure_password",
    "first_name": "Head",
    "last_name": "Chef",
    "role": "staff"
  }'
```

### Changing a Staff Password

```bash
curl -X POST \
  https://api.example.com/api/restaurants/123/staff/user-uuid/change-password/ \
  -H "Authorization: Token YOUR_AUTH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "new_password": "new_secure_password"
  }'
```

## Best Practices

1. **Secure Passwords**: Enforce strong password policies when creating new staff accounts
2. **Regular Rotation**: Consider implementing regular password rotation policies
3. **Limited Access**: Only grant manager roles to trusted personnel
4. **Audit Trail**: Consider implementing logging for staff management operations
5. **Account Recovery**: Have procedures in place for password recovery and account issues