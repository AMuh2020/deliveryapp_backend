# Discounts API Endpoints

Base URL: `/api/`

| Endpoint | Method | Description | Request Body |
|----------|--------|-------------|--------------|
| `orders/<int:order_id>/apply-discount/` | POST | Apply a discount code to an order | `{"discount_code": "..."}` |
