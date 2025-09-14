from django.urls import path, include

from .views import OrderViewSet, simulate_assign_order, order_detail
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register(r'orders', OrderViewSet, basename='orders')
# urlpatterns = router.urls

urlpatterns = [
    path('', include(router.urls)),
    path('restaurants/<int:pk>/orders/<int:order_pk>/', order_detail, name='restaurant-order-detail'),
    path('simulate_assign_order/<str:driver_id>/', simulate_assign_order, name='api_simulate_assign_order'),
]