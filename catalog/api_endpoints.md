# Catalog API Endpoints

Base URL: `/api/catalog/`

| Endpoint | Method | Description | Request Body |
|----------|--------|-------------|--------------|
| `products/` | GET/POST | List or create products | `{"name": "...", "description": "...", "price": "...", "business": id, "category": id, "is_available": true}` |
| `products/<id>/` | GET/PUT/PATCH/DELETE | Retrieve, update or delete a product | Same as POST (for PUT/PATCH) |
| `categories/` | GET/POST | List or create product categories | `{"name": "...", "business": id, "description": "..."}` |
| `categories/<id>/` | GET/PUT/PATCH/DELETE | Retrieve, update or delete a category | Same as POST (for PUT/PATCH) |
