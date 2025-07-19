from django.urls import include, path
from rest_framework import routers
from .views import RestaurantViewSet
# from .views import get_restaurant_menu

router = routers.DefaultRouter()
router.register(r'restaurants', RestaurantViewSet)
urlpatterns = router.urls