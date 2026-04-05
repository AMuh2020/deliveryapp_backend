# Transactions API Endpoints

Base URL: `/api/`

| Endpoint | Method | Description |
|----------|--------|-------------|
| `transactions/` | GET/POST | List or create transactions |
| `transactions/<id>/` | GET | Retrieve a transaction |
| `transactions/<reference>/refund/` | POST | Process a refund for a transaction |
| `transactions/webhook/` | POST | Payment gateway (Paystack) webhook |
