from django.urls import include, path
from rest_framework import routers
from .views import RestaurantViewSet
from .views import cuisines_list

router = routers.DefaultRouter()
router.register(r'restaurants', RestaurantViewSet)
urlpatterns = [
    path('cuisines/', cuisines_list, name='cuisines-list'),
    path('', include(router.urls)),
]