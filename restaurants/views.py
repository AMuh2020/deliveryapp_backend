from rest_framework import viewsets
from .models import Restaurant, MenuCategory, MenuItem, MenuItemOption, OptionChoice
from .serializers import RestaurantSerializer, MenuCategorySerializer, MenuItemSerializer, MenuItemOptionSerializer, OptionChoiceSerializer
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

class RestaurantViewSet(viewsets.ModelViewSet):
    queryset = Restaurant.objects.all()
    serializer_class = RestaurantSerializer
    permission_classes = [IsAuthenticated]

    def list(self, request, *args, **kwargs):
        data = super().list(request, *args, **kwargs)
        print(f"Request user: {request.user}")
        print(f"List of restaurants: {data.data}")
        return data

    @action(detail=True, methods=['get'])
    def menu(self, request, pk=None):
        try:
            restaurant = self.get_object()
        except Exception as e:
            return Response({'error': 'Restaurant not found'}, status=404)
        if not restaurant:
            return Response({'error': 'Restaurant not found'}, status=404)
        menu_categories = MenuCategory.objects.filter(restaurant=restaurant)
        menu_items = MenuItem.objects.filter(restaurant=restaurant)
        serializer = {
            'categories': MenuCategorySerializer(menu_categories, many=True).data,
            'items': MenuItemSerializer(menu_items, many=True).data
        }
        return Response(serializer)
    

class MenuItemViewSet(viewsets.ModelViewSet):
    queryset = MenuItem.objects.all()
    serializer_class = MenuItemSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=['get'])
    def options(self, request, pk=None):
        menu_item = self.get_object()
        options = MenuItemOption.objects.filter(menu_item=menu_item)
        serializer = MenuItemOptionSerializer(options, many=True)
        return Response(serializer.data)

