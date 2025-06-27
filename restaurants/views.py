from rest_framework import viewsets
from .models import Restaurant, MenuCategory, MenuItem, MenuItemOption, OptionChoice
from .serializers import RestaurantSerializer, MenuCategorySerializer, MenuItemSerializer, MenuItemOptionSerializer, OptionChoiceSerializer
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

class RestaurantViewSet(viewsets.ModelViewSet):
    queryset = Restaurant.objects.all()
    serializer_class = RestaurantSerializer
    # permission_classes = [IsAuthenticated]

    # List all restaurants
    # @action(detail=False, methods=['get'])
    # def list_restaurants(self, request):
    #     restaurants = self.queryset
    #     serializer = self.get_serializer(restaurants, many=True)
    #     return Response(serializer.data)

    # def list(self, request, *args, **kwargs):
    #     print("request headers: ", request.headers)
    #     queryset = self.get_queryset()
    #     serializer = self.get_serializer(queryset, many=True)
    #     return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def menu(self, request, pk=None):
        restaurant = self.get_object()
        menu_items = MenuItem.objects.filter(restaurant=restaurant)
        serializer = MenuItemSerializer(menu_items, many=True)
        return Response(serializer.data)
