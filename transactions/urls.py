from django.urls import path
from .views import TransactionInitView, TransactionVerifyView, TransactionCancelView
from rest_framework.routers import DefaultRouter

# router = DefaultRouter()
# router.register(r'transactions', TransactionView, basename='transactions')
# urlpatterns = router.urls

urlpatterns = [
    path('transactions/init/', TransactionInitView.as_view(), name='transaction-init'),
    path('transactions/<reference>/verify/', TransactionVerifyView.as_view(), name='transaction-verify'),
    path('transactions/<reference>/cancel/', TransactionCancelView.as_view(), name='transaction-cancel'),
]