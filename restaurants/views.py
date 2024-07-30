from rest_framework import viewsets
from .models import Restaurant, FoodItem, Addon, Category
from .serializers import RestaurantSerializer, FoodItemSerializer, AddonSerializer, CategorySerializer
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated


class RestaurantViewSet(viewsets.ModelViewSet):
    queryset = Restaurant.objects.all()
    serializer_class = RestaurantSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=['get'], permission_classes=[IsAuthenticated])
    def menu(self, request, pk=None):
        restaurant = Restaurant.objects.get(id=pk)
        food_items = restaurant.food_items.all()
        serializer = FoodItemSerializer(food_items, many=True)
        
        # list of categories for the restaurant
        categories = restaurant.categories.all()
        category_serializer = CategorySerializer(categories, many=True)

        return Response({
            'food_items': serializer.data,
            'categories': category_serializer.data
        })



# @api_view(['GET'])
# @permission_classes([IsAuthenticated])
# def get_restaurant_menu(request, restaurant_id):
#     restaurant = Restaurant.objects.get(id=restaurant_id)
#     food_items = restaurant.food_items.all()
#     serializer = FoodItemSerializer(food_items, many=True, context={'request': request})
#     return Response(serializer.data)

class FoodItemViewSet(viewsets.ModelViewSet):
    queryset = FoodItem.objects.all()
    serializer_class = FoodItemSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=['get'], permission_classes=[IsAuthenticated])
    def addons(self, request, pk=None):
        """
        This custom action returns all addons for a specific food item.
        """
        food_item = self.get_object()
        addons = food_item.addons.all()
        serializer = AddonSerializer(addons, many=True, context={'request': request})
        return Response(serializer.data)

class AddonViewSet(viewsets.ModelViewSet):
    queryset = Addon.objects.all()
    serializer_class = AddonSerializer
    permission_classes = [IsAuthenticated]