# Businesses API Endpoints

Base URL: `/api/businesses/`

| Endpoint | Method | Description | Request Body |
|----------|--------|-------------|--------------|
| `businesses/` | GET/POST | List or create businesses | `{"name": "...", "business_type": "RESTAURANT/RETAIL/PHARMACY", "phone_number": "...", "email": "...", "delivery_fee": "...", "average_delivery_time": 30}` |
| `businesses/<id>/` | GET/PUT/PATCH/DELETE | Retrieve, update or delete a business | Same as POST (for PUT/PATCH) |
