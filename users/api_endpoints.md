# Users API Endpoints

Base URL: `/api/users/`

| Endpoint | Method | Description | Request Body |
|----------|--------|-------------|--------------|
| `sign-in/` | POST | User login | `{"identifier": "...", "password": "...", "user_type": "...", "fcm_token": "..."}` OR `{"token": "..."}` |
| `sign-out/` | POST | User logout | N/A |
| `token-auth/` | POST | Authenticate with token | `{"token": "..."}` |
| `customer/sign-up/` | POST | Customer registration | `{"phone_number": "...", "password": "...", "first_name": "...", "last_name": "...", "fcm_token": "..."}` |
| `customer/profile/` | GET/PATCH | View/Update customer profile | `{"first_name": "...", "last_name": "...", "email": "..."}` (for PATCH) |
| `customer/address/` | GET/POST | View/Add customer addresses | See [Locations API](file:///Users/amal/Desktop/programming/amalworks/delivery_app/deliveryapp_backend/locations/api_endpoints.md) |
| `otp/` | POST | OTP management | `{"otp_code": "...", "phone_number": "..."}` |
| `send-fcm-test/<uuid>/` | GET | Test FCM notification | N/A |
| `send-sms-test/<phone_number>/` | GET | Test SMS message | N/A |
| `login-error/` | POST | Log login errors | `{"error_message": "...", "stack_trace": "..."}` |
