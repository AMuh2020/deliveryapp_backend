# Locations API Endpoints

Base URL: `/api/`

| Endpoint | Method | Description | Request Body |
|----------|--------|-------------|--------------|
| `addresses/` | GET/POST | List or add addresses | `{"street_address": "...", "city": "...", "state": "...", "postal_code": "...", "latitude": 8.4799, "longitude": 4.5418, "is_default": true}` |
| `addresses/<address_id>/delete/` | DELETE | Delete a specific address | N/A |
