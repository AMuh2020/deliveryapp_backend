from rest_framework import viewsets, generics, status
from .models import Restaurant, MenuCategory, MenuItem, MenuItemOption, OptionChoice, Cuisine
from .serializers import RestaurantSerializer, MenuCategorySerializer, MenuItemSerializer, MenuItemOptionSerializer, OptionChoiceSerializer, CuisineSerializer
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from orders.serializers import OrderSerializer, OrderDetailSerializer
from orders.models import Order
from users.models import RestaurantStaffProfile
from django.forms.models import model_to_dict
from .permissions import IsRestaurantStaff, IsRestaurantStaffByPk
from django.contrib.auth import get_user_model
from .utils import duplicate_menu_items_to_restaurants
from django.db.models import Q

import requests
from django.conf import settings

class RestaurantViewSet(viewsets.ModelViewSet):
    queryset = Restaurant.objects.all()
    serializer_class = RestaurantSerializer
    # permission_classes = [IsAuthenticated]

    def list(self, request, *args, **kwargs):
        # Handle search query parameter
        query = request.query_params.get('query', None)
        queryset = self.get_queryset()
        
        if query:
            # Search across multiple fields
            queryset = queryset.filter(
                Q(name__icontains=query) |
                Q(description__icontains=query) |
                Q(cuisines__name__icontains=query)
            ).distinct()
            # print(f"Search query: {query}, Results: {queryset.count()}")
        
        # TODO: Implement pagination if needed
        # # Apply pagination to the filtered queryset
        # page = self.paginate_queryset(queryset)
        # if page is not None:
        #     serializer = self.get_serializer(page, many=True)
        #     return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        print(f"Request user: {request.user}")
        print(f"List of restaurants: {len(serializer.data)} results")
        return Response(serializer.data)

    # endpoint for restaurant staff to manage their restaurant
    def update(self, request, *args, **kwargs):
        """Restrict restaurant updates to their staff only"""
        restaurant = self.get_object()
        if not request.user.is_authenticated:
            return Response(
                {"detail": "Authentication credentials were not provided."}, 
                status=status.HTTP_401_UNAUTHORIZED
            )
        try:
            RestaurantStaffProfile.objects.get(user=request.user, restaurant=restaurant)
        except RestaurantStaffProfile.DoesNotExist:
            return Response(
                {"detail": "You do not have permission to perform this action."}, 
                status=status.HTTP_403_FORBIDDEN
            )
        return super().update(request, *args, **kwargs)
    
    @permission_classes([IsAuthenticated])
    def destroy(self, request, *args, **kwargs):
        """Disable restaurant deletion"""
        return Response(
            {"detail": "Restaurants cannot be deleted"}, 
            status=status.HTTP_405_METHOD_NOT_ALLOWED
        )

    @action(detail=True, methods=['get'], url_path='menu')
    def menu(self, request, pk=None):
        """Public menu view for customers - includes all nested data"""
        restaurant = self.get_object()
        
        # Check if user is restaurant staff for this restaurant
        is_staff = False
        if request.user.is_authenticated:
            try:
                RestaurantStaffProfile.objects.get(user=request.user, restaurant=restaurant)
                is_staff = True
            except RestaurantStaffProfile.DoesNotExist:
                pass
        
        menu_categories = MenuCategory.objects.filter(restaurant=restaurant)
        
        # Staff sees all items, customers see only available
        if is_staff:
            menu_items = MenuItem.objects.filter(restaurant=restaurant)
        else:
            menu_items = MenuItem.objects.filter(restaurant=restaurant, is_available=True)
        
        menu_items = menu_items.prefetch_related('options__choices')
        
        data = {
            'categories': MenuCategorySerializer(menu_categories, many=True).data,
            'items': MenuItemSerializer(menu_items, many=True).data
        }
        return Response(data)

    # menu items post endpoint
    @action(detail=True, methods=['post'], url_path='menu/items', permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def add_menu_item(self, request, pk=None):
        restaurant = self.get_object()
        serializer = MenuItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(restaurant=restaurant)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    # endpoint for managing menu items
    @action(detail=True, methods=['put', 'patch', 'delete'], url_path=r'menu/items/(?P<menu_item_pk>\d+)', permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def manage_menu_item(self, request, pk=None, menu_item_pk=None):
        restaurant = self.get_object()
        if request.method in ['PUT', 'PATCH']:
            try:
                item = MenuItem.objects.get(id=menu_item_pk, restaurant=restaurant)
            except MenuItem.DoesNotExist:
                return Response({'error': 'Menu item not found'}, status=status.HTTP_404_NOT_FOUND)
            serializer = MenuItemSerializer(item, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        elif request.method == 'DELETE':
            try:
                item = MenuItem.objects.get(id=menu_item_pk, restaurant=restaurant)
                item.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)
            except MenuItem.DoesNotExist:
                return Response({'error': 'Menu item not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # menu item options POST
    @action(detail=True, methods=['post'], url_path=r'menu/items/(?P<menu_item_pk>\d+)/options', permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def menu_item_options(self, request, pk=None, menu_item_pk=None):
        try:
            menu_item = MenuItem.objects.get(id=menu_item_pk)
        except MenuItem.DoesNotExist:
            return Response({'error': 'Menu item not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = MenuItemOptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(menu_item=menu_item)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


    # endpoint for menu item option management
    @action(detail=True, methods=['put', 'patch', 'delete'], url_path=r'menu/items/(?P<menu_item_pk>\d+)/options/(?P<option_pk>\d+)', permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def menu_item_option(self, request, pk=None, menu_item_pk=None, option_pk=None):
        try:
            option = MenuItemOption.objects.get(id=option_pk)
        except MenuItemOption.DoesNotExist:
            return Response({'error': 'Option not found'}, status=status.HTTP_404_NOT_FOUND)
        if request.method in ['PUT', 'PATCH']:
            
            serializer = MenuItemOptionSerializer(option, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        elif request.method == 'DELETE':
            option.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

    # endpoint for option choice choice post
    @action(detail=True, methods=['post'], 
            url_path=r'menu/items/(?P<menu_item_pk>\d+)/options/(?P<option_pk>\d+)/choices', 
            permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def option_choices(self, request, pk=None, menu_item_pk=None, option_pk=None):
        try:
            option = MenuItemOption.objects.get(id=option_pk)
        except MenuItemOption.DoesNotExist:
            return Response({'error': 'Option not found'}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = OptionChoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(option=option)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    # endpoint for option choice management
    @action(detail=True, methods=['put', 'patch', 'delete'], 
            url_path=r'menu/items/(?P<menu_item_pk>\d+)/options/(?P<option_pk>\d+)/choices/(?P<choice_pk>\d+)', 
            permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def option_choice(self, request, pk=None, menu_item_pk=None, option_pk=None, choice_pk=None):
        try:
            choice = OptionChoice.objects.get(id=choice_pk)
        except OptionChoice.DoesNotExist:
            return Response({'error': 'Choice not found'}, status=status.HTTP_404_NOT_FOUND)
        if request.method in ['PUT', 'PATCH']:
            serializer = OptionChoiceSerializer(choice, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        elif request.method == 'DELETE':
            choice.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

    # endpoint for categories management
    @action(detail=True, methods=['post'], url_path='categories', permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def categories(self, request, pk=None):
        restaurant = self.get_object()
        serializer = MenuCategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(restaurant=restaurant)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['put', 'patch', 'delete'], url_path=r'categories/(?P<cat_id>\d+)', 
            permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def category(self, request, pk=None, cat_id=None):
        restaurant = self.get_object()
        try:
            category = MenuCategory.objects.get(id=cat_id, restaurant=restaurant)
        except MenuCategory.DoesNotExist:
            return Response({'error': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)

        if request.method in ['PUT', 'PATCH']:
            serializer = MenuCategorySerializer(category, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        elif request.method == 'DELETE':
            category.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
    
    # see all orders for a restaurant
    @action(detail=True, methods=['get'], url_path='orders', permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def orders(self, request, pk=None):
        print("Entering orders action")
        print(f"Request user: {request.user}")
        restaurant = self.get_object()
        # Assuming you have an Order model related to Restaurant
        orders = Order.objects.filter(restaurant=restaurant)
        serializer = OrderDetailSerializer(orders, many=True, context={'request': request})
        # print(f"Orders for restaurant {restaurant.name}: {serializer.data}")
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], url_path='duplicate-menu', permission_classes=[IsAuthenticated, IsAdminUser])
    def duplicate_menu(self, request, pk=None):
        """
        Duplicate menu items from this restaurant to other restaurants.
        Admin-only endpoint for bulk menu management.
        """
        source_restaurant = self.get_object()
        
        # Get parameters from request
        target_restaurant_ids = request.data.get('target_restaurant_ids', [])
        menu_item_ids = request.data.get('menu_item_ids')  # Optional
        create_categories = request.data.get('create_categories', True)
        
        # Validation
        if not target_restaurant_ids:
            return Response(
                {"error": "target_restaurant_ids is required"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get target restaurants
        target_restaurants = Restaurant.objects.filter(id__in=target_restaurant_ids)
        if len(target_restaurants) != len(target_restaurant_ids):
            missing_ids = set(target_restaurant_ids) - set(target_restaurants.values_list('id', flat=True))
            return Response(
                {"error": f"Restaurant(s) with ID(s) {list(missing_ids)} not found"}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Perform duplication
        try:
            results = duplicate_menu_items_to_restaurants(
                source_restaurant=source_restaurant,
                target_restaurants=target_restaurants,
                menu_item_ids=menu_item_ids,
                create_categories=create_categories
            )
            
            if results['errors']:
                return Response(
                    {
                        "status": "partial_success",
                        "message": f"Duplicated {results['total_created']} items with some errors",
                        "results": results['per_restaurant'],
                        "errors": results['errors']
                    },
                    status=status.HTTP_207_MULTI_STATUS
                )
            else:
                return Response(
                    {
                        "status": "success",
                        "message": f"Successfully duplicated {results['total_created']} menu items to {len(target_restaurants)} restaurants",
                        "results": results['per_restaurant']
                    },
                    status=status.HTTP_200_OK
                )
                
        except Exception as e:
            return Response(
                {"error": f"Duplication failed: {str(e)}"}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['post'], url_path='fcm-tokens')
    def fcm_tokens(self, request, pk=None):
        """Register FCM token for push notifications"""
        fcm_token = request.data.get('fcm_token')
        if not fcm_token:
            return Response({"error": "FCM token is required"}, status=status.HTTP_400_BAD_REQUEST)
        user = request.user
        user = get_user_model().objects.get(id=user.id)

        user.fcm_token = fcm_token
        user.save()

        return Response({"message": "FCM token registered successfully"}, status=status.HTTP_200_OK)


@api_view(['GET'])
def cuisines_list(request):
    """Get all available cuisines"""
    cuisines = Cuisine.objects.all()
    serializer = CuisineSerializer(cuisines, many=True)
    return Response(serializer.data)

# might not be needed as only admins can set up restaurant payout details
# @api_view(['GET'])
# def list_banks(request):
#     """
#     List all banks for the restaurant payout setup.
#     gets the banks from paystack api
#     curl https://api.paystack.co/bank?currency=NGN
#     -H "Authorization: Bearer YOUR_SECRET_KEY"
#     -X GET
#     """
    

#     url = "https://api.paystack.co/bank"
#     headers = {
#         "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"
#     }
#     response = requests.get(url, headers=headers)
#     response.raise_for_status()
#     data = response.json()
#     print(f"List of banks: {data}")
#     return Response(data)
