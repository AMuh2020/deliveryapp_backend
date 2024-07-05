from django.urls import include, path
from rest_framework import routers
from .views import RestaurantViewSet, FoodItemViewSet, AddonViewSet
# from .views import get_restaurant_menu

router = routers.DefaultRouter()
router.register(r'restaurants', RestaurantViewSet)
router.register(r'fooditems', FoodItemViewSet)
router.register(r'addon', AddonViewSet)

urlpatterns = [
    path('api/', include(router.urls)),
    # path('restaurants/<int:restaurant_id>/menu/', get_restaurant_menu, name='get_restaurant_menu'),
    # path('fooditems/<int:food_item_id>/addons/', get_food_item_addons, name='get_food_item_addons'),
]