from rest_framework import viewsets, generics, status
from .models import Restaurant, MenuCategory, MenuItem, MenuItemOption, OptionChoice
from .serializers import RestaurantSerializer, MenuCategorySerializer, MenuItemSerializer, MenuItemOptionSerializer, OptionChoiceSerializer
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from orders.serializers import OrderSerializer, OrderDetailSerializer
from orders.models import Order
from users.models import RestaurantStaffProfile
from django.forms.models import model_to_dict
from orders.services import assign_order_to_driver_service

class RestaurantViewSet(viewsets.ModelViewSet):
    queryset = Restaurant.objects.all()
    serializer_class = RestaurantSerializer
    permission_classes = [IsAuthenticated]

    def list(self, request, *args, **kwargs):
        data = super().list(request, *args, **kwargs)
        print(f"Request user: {request.user}")
        print(f"List of restaurants: {data.data}")
        return data

    @action(detail=True, methods=['get', 'post'], url_path='menu')
    def menu(self, request, pk=None):
        try:
            restaurant = self.get_object()
        except Exception as e:
            print(f"Error retrieving restaurant: {e}")
            return Response({'error': 'Restaurant not found'}, status=404)
        if request.method == 'GET':
            menu_categories = MenuCategory.objects.filter(restaurant=restaurant)
            menu_items = MenuItem.objects.filter(restaurant=restaurant)
            data = {
                'categories': MenuCategorySerializer(menu_categories, many=True).data,
                'items': MenuItemSerializer(menu_items, many=True).data
            }
            print(data)
            return Response(data)
        elif request.method == 'POST':
            serializer = MenuItemSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(restaurant=restaurant)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    # endpoint to manage menu items
    @action(detail=True, methods=['get', 'post', 'put', 'patch', 'delete'], url_path=r'menu/(?P<menu_item_pk>\d+)')
    def menu_items(self, request, pk=None, menu_item_pk=None):
        # print(f"Request data: {request.data}")
        restaurant = self.get_object()
        # print(f"Restaurant: {restaurant}")
        if request.method == 'GET':
            menu_items = MenuItem.objects.filter(restaurant=restaurant)
            serializer = MenuItemSerializer(menu_items, many=True)
            return Response(serializer.data)
        elif request.method == 'POST':
            serializer = MenuItemSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(restaurant=restaurant)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        elif request.method in ['PUT', 'PATCH']:
            try:
                item = MenuItem.objects.get(id=menu_item_pk, restaurant=restaurant)
            except MenuItem.DoesNotExist:
                return Response({'error': 'Menu item not found'}, status=status.HTTP_404_NOT_FOUND)
            serializer = MenuItemSerializer(item, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        elif request.method == 'DELETE':
            item_id = request.data.get('id')
            try:
                item = MenuItem.objects.get(id=item_id, restaurant=restaurant)
                item.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)
            except MenuItem.DoesNotExist:
                return Response({'error': 'Menu item not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # see all orders for a restaurant
    @action(detail=True, methods=['get'], url_path='orders')
    def orders(self, request, pk=None):
        print("Entering orders action")
        print(f"Request user: {request.user}")
        # ensure only staff of the restaurant access this
        try:
            RestaurantStaffProfile.objects.get(user=request.user,restaurant=pk)
        except Exception as e:
            print(f"ERROR {e}")
            return Response({'error': 'Unauthorized'},status=status.HTTP_401_UNAUTHORIZED)
        restaurant = self.get_object()
        print(f"Restaurant: {restaurant}")
        if not restaurant:
            return Response({'error': 'Restaurant not found'}, status=404)
        
        # Assuming you have an Order model related to Restaurant
        orders = Order.objects.filter(restaurant=restaurant)
        serializer = OrderDetailSerializer(orders, many=True, context={'request': request})
        # print(f"Orders for restaurant {restaurant.name}: {serializer.data}")
        return Response(serializer.data)
    
    @action(detail=True, methods=['get', 'put', 'patch', 'delete'], url_path=r'orders/(?P<order_pk>\d+)')
    def order_detail(self, request, pk=None, order_pk=None):
        # pk is restaurant_id, order_pk is the order_id
        restaurant = self.get_object() # This gets the Restaurant instance for the given pk
        print(f"DEBUG: Processing request for Restaurant ID: {restaurant.id}")
        
        try:
            # Ensure the order belongs to this specific restaurant
            order = Order.objects.get(pk=order_pk, restaurant=restaurant)
        except Order.DoesNotExist:
            return Response({"detail": "Order not found for this restaurant."}, status=status.HTTP_404_NOT_FOUND)
        
        # print("DEBUG: Request method:", request.method)
        # print("DEBUG: Request data:", request.data)

        if request.method == 'GET':
            serializer = OrderDetailSerializer(order, context={'request': request})
            return Response(serializer.data)
        
        elif request.method == 'PUT':
            # For PUT, typically all fields are sent. If status change logic is here, adapt similarly.
            serializer = OrderDetailSerializer(order, data=request.data, context={'request': request})
            serializer.is_valid(raise_exception=True)
            serializer.save() # This will trigger pre_save for other status changes
            return Response(serializer.data)
        
        elif request.method == 'PATCH':
            print(f"DEBUG: PATCH request data: {request.data}")
            # --- Capture old status before applying partial update ---
            old_status = order.status 
            
            serializer = OrderDetailSerializer(order, data=request.data, partial=True, context={'request': request})
            serializer.is_valid(raise_exception=True)
            
            # --- Save the order with updated data ---
            serializer.save() # This updates the order instance and saves to DB

            # --- Conditional Trigger for Driver Assignment ---
            # Check if the 'status' field was part of the PATCH request data
            # AND if the new status is one that triggers assignment.
            # AND if the status actually changed to avoid re-triggering.
            
            # We assume the PATCH request will include 'status': 'RESTAURANT_ACCEPTED' or 'PREPARING'
            # and Order.OrderStatus.PENDING_RESTAURANT_ACCEPTANCE is the initial state.
            
            # Check if the status has changed AND it's a trigger status
            print(f"DEBUG: Old status: {old_status}, New status: {order.status}")
            if 'status' in request.data and \
               order.status != old_status and \
               order.status in ['accepted', 'preparing']:
                
                print(f"DEBUG: Order {order.id} status changed from {old_status} to {order.status}. Initiating driver assignment.")
                
                # Call the assignment service.
                # Since assign_order_to_driver_service is @sync_to_async, it will run off the main event loop
                # The @action decorated view is synchronous by default, so direct call is fine.
                assignment_initiated = assign_order_to_driver_service(order.id)
                print(f"DEBUG: Driver assignment initiated for order {order.id}: {assignment_initiated}")
                if not assignment_initiated:
                    print(f"WARNING: Driver assignment for order {order.id} was not initiated successfully or no driver found.")
                    # Optionally, include a message in the response for the restaurant
                    # serializer.data['assignment_status'] = 'failed'
                    # serializer.data['assignment_message'] = 'No drivers available or assignment error.'
                else:
                    print(f"DEBUG: Driver assignment for order {order.id} initiated successfully.")
                    # serializer.data['assignment_status'] = 'initiated'

            return Response(serializer.data)
        
        elif request.method == 'DELETE':
            order.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
    
    # endpoint for categories management
    @action(detail=True, methods=['get', 'post', 'put', 'patch', 'delete'], url_path='categories')
    def categories(self, request, pk=None):
        print(request.data)
        restaurant = self.get_object()
        print(f"Restaurant: {restaurant}")
        if request.method == 'GET':
            categories = MenuCategory.objects.filter(restaurant=restaurant)
            serializer = MenuCategorySerializer(categories, many=True)
            return Response(serializer.data)
        elif request.method == 'POST':
            serializer = MenuCategorySerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(restaurant=restaurant)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        elif request.method in ['PUT', 'PATCH']:
            category_id = request.data.get('id')
            try:
                category = MenuCategory.objects.get(id=category_id, restaurant=restaurant)
            except MenuCategory.DoesNotExist:
                return Response({'error': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)
            serializer = MenuCategorySerializer(category, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        elif request.method == 'DELETE':
            category_id = request.data.get('id')
            try:
                category = MenuCategory.objects.get(id=category_id, restaurant=restaurant)
                category.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)
            except MenuCategory.DoesNotExist:
                return Response({'error': 'Category not found'}, status=status.HTTP_404_NOT_FOUND)

    # endpoint for menu item options management
    @action(detail=True, methods=['get', 'post', 'put', 'patch', 'delete'], url_path=r'menu-items/(?P<menu_item_pk>\d+)/options')
    def menu_item_options(self, request, pk=None, menu_item_pk=None):
        if request.method == 'GET':
            try:
                menu_item = MenuItem.objects.get(id=menu_item_pk, restaurant=pk)
            except MenuItem.DoesNotExist:
                return Response({'error': 'Menu item not found'}, status=status.HTTP_404_NOT_FOUND)
            options = MenuItemOption.objects.filter(menu_item=menu_item)
            serializer = MenuItemOptionSerializer(options, many=True)
            return Response(serializer.data)
        elif request.method == 'POST':
            try:
                menu_item = MenuItem.objects.get(id=menu_item_pk, restaurant=pk)
            except MenuItem.DoesNotExist:
                return Response({'error': 'Menu item not found'}, status=status.HTTP_404_NOT_FOUND)
            serializer = MenuItemOptionSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(menu_item=menu_item)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        elif request.method in ['PUT', 'PATCH']:
            option_id = request.data.get('id')
            try:
                option = MenuItemOption.objects.get(id=option_id, menu_item__restaurant=pk)
            except MenuItemOption.DoesNotExist:
                return Response({'error': 'Option not found'}, status=status.HTTP_404_NOT_FOUND)
            serializer = MenuItemOptionSerializer(option, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        elif request.method == 'DELETE':
            option_id = request.data.get('id')
            try:
                option = MenuItemOption.objects.get(id=option_id, menu_item__restaurant=pk)
                option.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)
            except MenuItemOption.DoesNotExist:
                return Response({'error': 'Option not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # endpoint for option choices management
    @action(detail=True, methods=['get', 'post', 'put', 'patch', 'delete'], url_path=r'menu-items/(?P<menu_item_pk>\d+)/options/(?P<option_pk>\d+)/choices')
    def option_choices(self, request, pk=None, menu_item_pk=None, option_pk=None):
        if request.method == 'GET':
            try:
                option = MenuItemOption.objects.get(id=option_pk, menu_item__id=menu_item_pk, menu_item__restaurant=pk)
            except MenuItemOption.DoesNotExist:
                return Response({'error': 'Option not found'}, status=status.HTTP_404_NOT_FOUND)
            choices = OptionChoice.objects.filter(option=option)
            serializer = OptionChoiceSerializer(choices, many=True)
            return Response(serializer.data)
        elif request.method == 'POST':
            try:
                option = MenuItemOption.objects.get(id=option_pk, menu_item__id=menu_item_pk, menu_item__restaurant=pk)
            except MenuItemOption.DoesNotExist:
                return Response({'error': 'Option not found'}, status=status.HTTP_404_NOT_FOUND)
            serializer = OptionChoiceSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(option=option)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        elif request.method in ['PUT', 'PATCH']:
            choice_id = request.data.get('id')
            try:
                choice = OptionChoice.objects.get(id=choice_id, option__id=option_pk, option__menu_item__id=menu_item_pk, option__menu_item__restaurant=pk)
            except OptionChoice.DoesNotExist:
                return Response({'error': 'Choice not found'}, status=status.HTTP_404_NOT_FOUND)
            serializer = OptionChoiceSerializer(choice, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        elif request.method == 'DELETE':
            choice_id = request.data.get('id')
            try:
                choice = OptionChoice.objects.get(id=choice_id, option__id=option_pk, option__menu_item__id=menu_item_pk, option__menu_item__restaurant=pk)
                choice.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)
            except OptionChoice.DoesNotExist:
                return Response({'error': 'Choice not found'}, status=status.HTTP_404_NOT_FOUND)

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

# this will be the view for restaurants to manage orders
# class RestaurantManagement(generics.GenericAPIView):
