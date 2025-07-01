from rest_framework import serializers
from .models import Order, OrderItem, OrderItemChoices
from restaurants.models import MenuItem, MenuItemOption, OptionChoice
from users.models import CustomerProfile
from locations.models import Address
from locations.serializers import AddressSerializer
from restaurants.serializers import RestaurantSerializer

class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = '__all__'
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        # Add customer details to the order representation
        # if instance.customer:
        #     representation['customer'] = {
        #         'id': instance.customer.id,
        #         'name': instance.customer.user.get_full_name(),
        #         'email': instance.customer.user.email,
        #         'phone_number': instance.customer.phone_number
        #     }
        print(f"Instance customer: {instance.customer}")
        if instance.restaurant:
            representation['restaurant'] = RestaurantSerializer(instance.restaurant).data
        # Add delivery address details to the order representation
        if instance.delivery_address:
            representation['delivery_address'] = AddressSerializer(instance.delivery_address).data
        return representation
        

class OrderItemSendSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = '__all__'
    
    # add menu item details to the order item
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        menu_item = instance.menu_item
        if menu_item:
            representation['menu_item'] = {
                'id': menu_item.id,
                'name': menu_item.name,
                'description': menu_item.description,
                'image': menu_item.image.url if menu_item.image else None,
                'price': str(menu_item.price)  # Convert Decimal to string for JSON serialization
            }
        return representation

class OrderItemChoicesSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItemChoices
        fields = '__all__'

class OrderItemCreateSerializer(serializers.ModelSerializer):
    # menu_item_id = serializers.IntegerField()
    # order_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    # quantity = serializers.IntegerField(default=1)
    # special_instructions = serializers.CharField(required=False, allow_blank=True)
    # options eg.
    # 'options': [
	# 	 {
	# 		"name": string,
	# 		"price_impact": float,
	# 		"allow_multiple_choice": bool,
	# 		"selected_choices":["",...]
	# 	 },
	# 	 ...
	# ],
    options = serializers.ListField(
        child=serializers.DictField(
            # child=serializers.CharField()
        ),
        required=False,
        allow_empty=True
    )

    class Meta:
        model = OrderItem
        fields = [
            'menu_item', 'unit_price', 'quantity', 'special_instructions', 'options'
        ]

    def validate_options(self, value):
        print(f"Validating options: {value}")
        if not isinstance(value, list):
            raise serializers.ValidationError("Options must be a list of dictionaries.")
        for option in value:
            if not isinstance(option, dict):
                raise serializers.ValidationError("Each option must be a dictionary.")
            if 'name' not in option or 'selected_choices' not in option:
                raise serializers.ValidationError("Each option must have 'name' and 'selected_choices'.")
            if not isinstance(option['selected_choices'], list):
                raise serializers.ValidationError("'selected_choices' must be a list.")
        print("Options validation passed.")
        return value

    def create(self, validated_data):
        print(f"Creating order item with data: {validated_data}")
        order = validated_data.pop('order', None)  # Get the order if provided
        menu_item = validated_data['menu_item']
        order_price = validated_data['unit_price']
        quantity = validated_data.get('quantity', 1)
        special_instructions = validated_data.get('special_instructions', '')
        options_data = validated_data.get('options', [])

        # menu_item = MenuItem.objects.get(menu_item=menu_item)
        order_item = OrderItem.objects.create(
            order=order,  # Set the order if provided
            menu_item=menu_item,
            product_name=menu_item.name,
            quantity=quantity,
            unit_price=order_price,
            special_instructions=special_instructions
        )
        # Process options if provided
        for option_data in options_data:
            print(f"Processing option data: {option_data}")
            option_name = option_data.get('name')
            price_impact = option_data.get('price_impact', 0.00)
            allow_multiple_choices = option_data.get('allow_multiple_choices', False)
            selected_choices = option_data.get('selected_choices', [])

            # Get the MenuItemOption instance
            try:
                menu_item_option = MenuItemOption.objects.get(menu_item=menu_item, name=option_name)
            except MenuItemOption.DoesNotExist:
                raise serializers.ValidationError(f"Menu item option '{option_name}' does not exist.")

            # Create OrderItemChoices for each selected choice
            for choice_name in selected_choices:
                try:
                    choice = OptionChoice.objects.get(option=menu_item_option, name=choice_name)
                except OptionChoice.DoesNotExist:
                    raise serializers.ValidationError(f"Option choice '{choice_name}' does not exist for option '{option_name}'.")

                OrderItemChoices.objects.create(
                    order_item=order_item,
                    option=menu_item_option,
                    choice=choice,
                    choice_name=choice.name
                )
        # Return the created order item and its options
        order_item.options = options_data  # Add options to the order item for response
        # order_item.save()  # Save the order item with options
        print(f"Order item created: {order_item}")
        return order_item

class OrderCreateSerializer(serializers.ModelSerializer):
    delivery_address = serializers.PrimaryKeyRelatedField(
        queryset=Address.objects.all(),
        required=True,
        help_text="Primary key of the delivery address"
    )
    items = serializers.ListField()
    # OrderItemCreateSerializer(many=True, write_only=True)
    class Meta:
        model = Order
        fields = [
            'restaurant', 'delivery_address', 
            'special_instructions', 
            'proof_of_delivery_image', 'items'
        ]

    def create(self, validated_data):
        print(f"Creating order with data: {validated_data}")
        items_data = validated_data.pop('items')
        
        user = validated_data.pop('user')  # Assuming customer is a ForeignKey to User or CustomerProfile
        customer = CustomerProfile.objects.get(user=user)
        validated_data['customer'] = customer
        # validated_data['customer'] = user  # Set the customer field to the user
        # calcuulate total amount without delivery fee
        # set address
        print(f"Delivery address ID: {validated_data['delivery_address']}")
        delivery_address = Address.objects.get(id=validated_data['delivery_address'].id)
        validated_data['delivery_address'] = delivery_address
        # validated_data['delivery_address'] = customer.address
        validated_data['total_amount'] = 0.00
        validated_data['subtotal_amount'] = 0.00  # Initialize subtotal amount
        order = Order.objects.create(**validated_data)
        for item_data in items_data:
            print(f"Going into {item_data}")
            item_serializer = OrderItemCreateSerializer(data=item_data)
            item_serializer.is_valid(raise_exception=True)
            item_serializer.save(order=order)
        
        subtotal_amount = sum(float(item['unit_price']) * int(item['quantity']) for item in items_data)
        print(f"Subtotal amount calculated: {subtotal_amount}")
        order.subtotal_amount = subtotal_amount

        # TODO: Handle delivery fee, probably after setup of PostGIS, to do dynamic distance calculations
        delivery_fee = 0  # Placeholder for delivery fee calculation
        order.delivery_fee = delivery_fee

        # TODO: Handle service fee after payment gateway setup
        service_fee = 10.00  # Placeholder for service fee calculation
        order.service_fee = service_fee

        # Calculate total amount
        order.total_amount = subtotal_amount + delivery_fee + service_fee

        # Save the order instance to the database
        order.save()
        
        print(f"Order created: {order.id}, Total Amount: {order.total_amount}")
        return order
    