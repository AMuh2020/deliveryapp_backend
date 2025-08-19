from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import TransactionViewSet, TransactionRefundView, TransactionWebhookView

router = DefaultRouter()
router.register(r'transactions', TransactionViewSet, basename='transaction')

urlpatterns = [
    path('transactions/', include(router.urls)),
    path('transactions/<str:reference>/refund/', TransactionRefundView.as_view(), name='transaction-refund'),
    path('transactions/webhook/', TransactionWebhookView.as_view(), name='transaction-webhook'),
]