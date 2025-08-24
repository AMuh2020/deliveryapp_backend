from django.urls import path, include

from .views import OrderViewSet, simulate_assign_order
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register(r'orders', OrderViewSet, basename='orders')
# urlpatterns = router.urls

urlpatterns = [
    path('', include(router.urls)),
    path('simulate_assign_order/<str:driver_id>/', simulate_assign_order, name='api_simulate_assign_order'),
]