# from django.urls import path, include

from .views import OrderViewSet
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register(r'orders', OrderViewSet, basename='orders')
urlpatterns = router.urls

# urlpatterns = [
#     path('api/', include(router.urls)),
#     path('api/create_order', SaveOrderView.as_view(), name='api_save_order'),
# ]