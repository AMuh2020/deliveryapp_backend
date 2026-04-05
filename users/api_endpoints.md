# Users API Endpoints

Base URL: `/api/users/`

| Endpoint | Method | Description |
|----------|--------|-------------|
| `sign-in/` | POST | User login |
| `sign-out/` | POST | User logout |
| `token-auth/` | POST | Authenticate with token |
| `customer/sign-up/` | POST | Customer registration |
| `customer/profile/` | GET/PATCH | View/Update customer profile |
| `customer/address/` | GET/POST | View/Add customer addresses |
| `otp/` | POST | OTP management (Viewset) |
| `send-fcm-test/<uuid>/` | GET | Test FCM notification |
| `send-sms-test/<phone_number>/` | GET | Test SMS message |
| `login-error/` | POST | Log login errors |
