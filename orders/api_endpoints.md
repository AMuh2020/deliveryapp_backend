# Orders API Endpoints

Base URL: `/api/`

| Endpoint | Method | Description |
|----------|--------|-------------|
| `orders/` | GET/POST | List or create orders |
| `orders/<id>/` | GET/PUT/PATCH/DELETE | Retrieve, update or delete an order |
| `restaurants/<pk>/orders/<order_pk>/` | GET | Order detail (legacy view) |
| `simulate_assign_order/<driver_id>/` | POST | Simulate order assignment for testing |
