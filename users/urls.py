from django.urls import path
from .views import(
    SignInView,
    CustomerSignUpView,
    SignOutView,
    CustomerProfileView,
    CustomerAddressView,
    OTPView,
    send_fcm_test,
    send_sms_test,
    log_login_error,
)
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register(r'otp', OTPView, basename='otp')

urlpatterns = [
    path('sign-in/', SignInView.as_view(), name='login'),
    path('sign-out/', SignOutView.as_view(), name='logout'),
    path('token-auth/', SignInView.as_view(), name='sign_in_with_token'),
    path('customer/sign-up/', CustomerSignUpView.as_view(), name='sign_up'),
    path('customer/profile/', CustomerProfileView.as_view(), name='customer_profile'),
    path('customer/address/', CustomerAddressView.as_view(), name='customer_address'),
    path('send-fcm-test/<str:uuid>/', send_fcm_test, name='send_fcm_test'),
    path('send-sms-test/<str:phone_number>/', send_sms_test, name='send_sms_test'),
    path('login-error/', log_login_error, name='login_error_logs'),
] + router.urls