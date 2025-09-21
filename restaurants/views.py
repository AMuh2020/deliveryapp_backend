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
from .serializers_staff import RestaurantStaffUserSerializer, PasswordChangeSerializer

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
    
    # endpoints to manage restaurant staff
    
    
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
    
    # Restaurant staff management actions
    @action(detail=True, methods=['get'], url_path='staff', permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def list_staff(self, request, pk=None):
        """List all staff accounts for this restaurant"""
        restaurant = self.get_object()
        
        # Check if user is a manager
        try:
            user_profile = RestaurantStaffProfile.objects.get(user=request.user, restaurant=restaurant)
            if user_profile.role != 'manager' and not request.user.is_superuser:
                return Response({"error": "Only restaurant managers can view staff accounts"}, 
                               status=status.HTTP_403_FORBIDDEN)
        except RestaurantStaffProfile.DoesNotExist:
            if not request.user.is_superuser:
                return Response({"error": "You do not have permission to view staff accounts"}, 
                               status=status.HTTP_403_FORBIDDEN)
        
        # Get all staff profiles for this restaurant
        staff_profiles = RestaurantStaffProfile.objects.filter(restaurant=restaurant).select_related('user')
        
        # Get user data
        staff_users = [profile.user for profile in staff_profiles]
        serializer = RestaurantStaffUserSerializer(staff_users, many=True)
        
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='staff', permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def add_staff(self, request, pk=None):
        """Create a new staff account for this restaurant"""
        restaurant = self.get_object()
        
        # Check if user is a manager
        try:
            user_profile = RestaurantStaffProfile.objects.get(user=request.user, restaurant=restaurant)
            if user_profile.role != 'manager' and not request.user.is_superuser:
                return Response({"error": "Only restaurant managers can create staff accounts"}, 
                               status=status.HTTP_403_FORBIDDEN)
        except RestaurantStaffProfile.DoesNotExist:
            if not request.user.is_superuser:
                return Response({"error": "You do not have permission to create staff accounts"}, 
                               status=status.HTTP_403_FORBIDDEN)
        
        # Add restaurant_id to request data
        data = request.data.copy()
        data['restaurant_id'] = restaurant.id
        
        # Create new staff account
        serializer = RestaurantStaffUserSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['get', 'put', 'delete'], url_path='staff/(?P<user_id>[^/.]+)', 
           permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def manage_staff(self, request, pk=None, user_id=None):
        """Manage a specific staff account (get details, update, or delete)"""
        restaurant = self.get_object()
        
        # Check if user is a manager
        try:
            user_profile = RestaurantStaffProfile.objects.get(user=request.user, restaurant=restaurant)
            if user_profile.role != 'manager' and not request.user.is_superuser:
                return Response({"error": "Only restaurant managers can manage staff accounts"}, 
                               status=status.HTTP_403_FORBIDDEN)
        except RestaurantStaffProfile.DoesNotExist:
            if not request.user.is_superuser:
                return Response({"error": "You do not have permission to manage staff accounts"}, 
                               status=status.HTTP_403_FORBIDDEN)
                
        # Get the target staff user
        User = get_user_model()
        try:
            staff_user = User.objects.get(id=user_id)
            # Verify this user is a staff of this restaurant
            RestaurantStaffProfile.objects.get(user=staff_user, restaurant=restaurant)
        except (User.DoesNotExist, RestaurantStaffProfile.DoesNotExist):
            return Response({"error": "Staff account not found for this restaurant"}, 
                           status=status.HTTP_404_NOT_FOUND)
        
        if request.method == 'GET':
            # Get staff details
            serializer = RestaurantStaffUserSerializer(staff_user)
            return Response(serializer.data)
            
        elif request.method == 'PUT':
            # Update staff details (except password)
            data = {k: v for k, v in request.data.items() if k != 'password'}
            serializer = RestaurantStaffUserSerializer(staff_user, data=data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
        elif request.method == 'DELETE':
            # Delete staff account
            staff_user.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
    
    @action(detail=True, methods=['post'], url_path='staff/(?P<user_id>[^/.]+)/change-password', 
           permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def change_staff_password(self, request, pk=None, user_id=None):
        """Change a staff member's password"""
        restaurant = self.get_object()
        
        # Check if user is a manager or the staff member themselves
        is_self_update = request.user.id == user_id
        try:
            user_profile = RestaurantStaffProfile.objects.get(user=request.user, restaurant=restaurant)
            if user_profile.role != 'manager' and not is_self_update and not request.user.is_superuser:
                return Response({"error": "Only restaurant managers can change staff passwords"}, 
                               status=status.HTTP_403_FORBIDDEN)
        except RestaurantStaffProfile.DoesNotExist:
            if not request.user.is_superuser:
                return Response({"error": "You do not have permission to change staff passwords"}, 
                               status=status.HTTP_403_FORBIDDEN)
        
        # Get the target staff user
        User = get_user_model()
        try:
            staff_user = User.objects.get(id=user_id)
            # Verify this user is a staff of this restaurant
            RestaurantStaffProfile.objects.get(user=staff_user, restaurant=restaurant)
        except (User.DoesNotExist, RestaurantStaffProfile.DoesNotExist):
            return Response({"error": "Staff account not found for this restaurant"}, 
                           status=status.HTTP_404_NOT_FOUND)
        
        # Validate and change password
        serializer = PasswordChangeSerializer(data=request.data)
        if serializer.is_valid():
            staff_user.set_password(serializer.validated_data['new_password'])
            staff_user.save()
            return Response({"message": "Password changed successfully"})
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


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
