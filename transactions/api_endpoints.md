# Transactions API Endpoints

Base URL: `/api/`

| Endpoint | Method | Description | Request Body |
|----------|--------|-------------|--------------|
| `transactions/` | GET/POST | List or create transactions | `{"order": id, "amount": "...", "transaction_type": "PAYMENT/PAYOUT", "status": "PENDING/SUCCESS/FAILED", "reference": "..."}` |
| `transactions/<id>/` | GET | Retrieve a transaction | N/A |
| `transactions/<reference>/refund/` | POST | Process a refund for a transaction | N/A |
| `transactions/webhook/` | POST | Payment gateway (Paystack) webhook | Paystack-specific JSON payload |
