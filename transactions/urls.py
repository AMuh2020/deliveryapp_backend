from django.urls import path
from .views import TransactionInitView, TransactionVerifyView, TransactionCancelView, TransactionRefundView
from rest_framework.routers import DefaultRouter

# router = DefaultRouter()
# router.register(r'transactions', TransactionView, basename='transactions')
# urlpatterns = router.urls

urlpatterns = [
    path('transactions/init/', TransactionInitView.as_view(), name='transaction-init'),
    path('transactions/<str:reference>/verify/', TransactionVerifyView.as_view(), name='transaction-verify'),
    path('transactions/<str:reference>/cancel/', TransactionCancelView.as_view(), name='transaction-cancel'),
    path('transactions/<str:reference>/refund/', TransactionRefundView.as_view(), name='transaction-refund'),
]