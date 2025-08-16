from rest_framework import viewsets, generics, status
from .models import Restaurant, MenuCategory, MenuItem, MenuItemOption, OptionChoice, Cuisine
from .serializers import RestaurantSerializer, MenuCategorySerializer, MenuItemSerializer, MenuItemOptionSerializer, OptionChoiceSerializer, CuisineSerializer
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from orders.serializers import OrderSerializer, OrderDetailSerializer
from orders.models import Order
from users.models import RestaurantStaffProfile
from django.forms.models import model_to_dict
from orders.services import assign_order_to_driver_service
from .permissions import IsRestaurantStaff, IsRestaurantStaffByPk
from django.contrib.auth import get_user_model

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
            from django.db.models import Q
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
    
    @action(detail=True, methods=['get', 'put', 'patch', 'delete'], url_path=r'orders/(?P<order_pk>\d+)', 
            permission_classes=[IsAuthenticated, IsRestaurantStaff])
    def order_detail(self, request, pk=None, order_pk=None):
        restaurant = self.get_object() # This gets the Restaurant instance for the given pk
        print(f"DEBUG: Processing request for Restaurant ID: {restaurant.id}")
        
        try:
            # Ensure the order belongs to this specific restaurant
            order = Order.objects.get(pk=order_pk, restaurant=restaurant)
        except Order.DoesNotExist:
            return Response({"detail": "Order not found for this restaurant."}, status=status.HTTP_404_NOT_FOUND)

        if request.method == 'GET':
            serializer = OrderDetailSerializer(order, context={'request': request})
            return Response(serializer.data)
        
        elif request.method == 'PUT':
            # For PUT, typically all fields are sent. If status change logic is here, adapt similarly.
            serializer = OrderDetailSerializer(order, data=request.data, context={'request': request})
            serializer.is_valid(raise_exception=True)
            serializer.save() # This will trigger pre_save for other status changes
            return Response(serializer.data)
        
        elif request.method == 'PATCH' or request.method == 'PUT':
            print(f"DEBUG: PATCH request data: {request.data}")
            # --- Capture old status before applying partial update ---
            old_status = order.status
            
            serializer = OrderDetailSerializer(order, data=request.data, partial=True, context={'request': request})
            serializer.is_valid(raise_exception=True)
            
            # --- Save the order with updated data ---
            serializer.save() # This updates the order instance and saves to DB

            # since accepted is an intermediate state, we need to handle it
            if order.status == Order.Status.ACCEPTED:
                # switch to pending payment
                order.status = Order.Status.PENDING_PAYMENT
                order.save(update_fields=['status'])

            # --- Conditional Trigger for Driver Assignment ---
            # Check if the 'status' field was part of the PATCH request data
            # AND if the new status is one that triggers assignment.
            # AND if the status actually changed to avoid re-triggering.
            
            # We assume the PATCH request will include 'status': 'RESTAURANT_ACCEPTED' or 'PREPARING'
            # and Order.OrderStatus.PENDING_RESTAURANT_ACCEPTANCE is the initial state.
            
            # Check if the status has changed AND it's a trigger status
            # flow has been changed to accepted - pending payment - paid - assign driver
            # this is no longer needed
            print(f"DEBUG: Old status: {old_status}, New status: {order.status}")
            # if order.status != old_status and \
            #    order.status in [Order.Status.PAID]:
                
            #     print(f"DEBUG: Order {order.id} status changed from {old_status} to {order.status}. Initiating driver assignment.")
                
            #     # Call the assignment service.
            #     # Since assign_order_to_driver_service is @sync_to_async, it will run off the main event loop
            #     # The @action decorated view is synchronous by default, so direct call is fine.
            #     assign_order_to_driver_service(order.id)
                

            return Response(serializer.data)
        
        elif request.method == 'DELETE':
            order.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
    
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