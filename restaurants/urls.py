from django.urls import include, path
from rest_framework import routers
from .views import RestaurantViewSet, MenuItemViewSet
# from .views import get_restaurant_menu

router = routers.DefaultRouter()
router.register(r'restaurants', RestaurantViewSet)
router.register(r'menu-items', MenuItemViewSet)
urlpatterns = router.urls