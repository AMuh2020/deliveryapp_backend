from django.urls import path
from .views import InitTransactionView, PaymentProcessorWebhook, VerifyTransactionView, CancelTransactionView

urlpatterns = [
    path('api/init_transaction', InitTransactionView.as_view(), name='api_init_transaction'),
    path('api/transaction/cancel/<str:reference>', CancelTransactionView.as_view(), name='api_cancel'),
    path('api/verify_transaction', VerifyTransactionView.as_view(), name='api_verify_transaction'),
    path('api/transaction/endpoint', PaymentProcessorWebhook.as_view(), name='api_success'),
    # Other URLs
]