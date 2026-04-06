# Orders API Endpoints

Base URL: `/api/`

| Endpoint | Method | Description | Request Body |
|----------|--------|-------------|--------------|
| `orders/` | GET/POST | List or create orders | See **Order Creation Format** below |
| `orders/<id>/` | GET/PUT/PATCH/DELETE | Retrieve, update or delete an order | `{"status": "..."}` (for updates) |
| `orders/current-status/` | GET | Latest order or specific order (via `?order_id=X`) | N/A |
| `restaurants/<pk>/orders/<order_pk>/` | GET | Order detail (legacy view) | N/A |
| `simulate_assign_order/<driver_id>/` | POST | Simulate order assignment for testing | N/A |

### Order Creation Format (POST `/api/orders/`)

```json
{
  "business": 1,
  "delivery_address": 1,
  "special_instructions": "Leave at the door",
  "items": [
    {
      "product": 1,
      "unit_price": "1500.00",
      "quantity": 2,
      "special_instructions": "No onions",
      "options": [
        {
          "name": "Size",
          "option_id": 1,
          "price_impact": "0.00",
          "selected_choices": [{"id": 1, "name": "Large", "price_impact": "0.00"}]
        }
      ]
    }
  ]
}
```
