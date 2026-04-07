from rest_framework import serializers
from .models import Order, OrderItem, OrderItemChoices, OrderItemOption
from users.models import CustomerProfile
from locations.models import Address
from locations.serializers import AddressSerializer
from businesses.serializers import BusinessSerializer
from catalog.serializers import ProductSerializer, OptionChoiceSerializer
from .utils import generate_delivery_confirm_code
from django.utils import timezone
from django.db import transaction
from .services import handle_order_status_change

# --- 1. Deepest Level: OptionChoice Detail ---
# This serializer gives details of the specific choice made (e.g., "Thin Crust")
class OptionChoiceDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItemChoices
        fields = ['id', 'choice_name', 'choice_price_impact']

# --- 2. Link: OrderItemOption to OptionChoice ---
# This serializer captures which option was selected for a specific item in an order.
class OrderItemOptionSerializer(serializers.ModelSerializer):
    # Nest the OptionChoiceDetailSerializer to get full details of the choice
    option_choices = OptionChoiceDetailSerializer(many=True, read_only=True)

    class Meta:
        model = OrderItemOption
        fields = ['id', 'option_name', 'option_choices', 'price_impact']

class OrderItemSerializer(serializers.ModelSerializer):
    selected_options = OrderItemOptionSerializer(many=True, read_only=True)
    
    class Meta:
        model = OrderItem
        fields = ['id', 'product', 'product_name', 'quantity', 'unit_price', 'special_instructions', 'selected_options']
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        # Add product details to the order item representation
        if instance.product:
            representation['product'] = ProductSerializer(instance.product).data
        return representation

# TODO: split into separate serializers for each user type
class OrderSerializer(serializers.ModelSerializer):
    business = BusinessSerializer(read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    delivery_address = AddressSerializer(read_only=True)
    driver_name = serializers.CharField(source='driver.user.get_full_name', read_only=True)
    driver_phone_number = serializers.CharField(source='driver.user.phone_number', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'business', 'items', 'delivery_address', 
            'driver_name', 'driver_phone_number',
            'order_date', 'status', 'is_assigned', 'payment_status', 'payment_method',
            'subtotal_amount', 'delivery_fee', 'service_fee', 'total_amount', 
            'digital_payment_amount', 'cash_payment_amount', 'discount_amount',
            'special_instructions', 'delivery_confirm_code',
            'estimated_delivery_time', 'actual_delivery_time',
            'created_at', 'updated_at', 'accepted_at',
            'paid_at', 'preparing_at', 'ready_at', 'delivered_at', 'cancelled_at'
        ]
        read_only_fields = ['id', 'status', 'total_amount', 'subtotal_amount', 'delivery_fee']

        

class OrderItemSendSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = '__all__'
    
    # add product details to the order item
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        product = instance.product
        if product:
            representation['product'] = ProductSerializer(product).data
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
            'product', 'unit_price', 'quantity', 'special_instructions', 'options'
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
        order = validated_data.pop('order', None)
        product = validated_data['product']
        base_price = validated_data['unit_price']
        quantity = validated_data.get('quantity', 1)
        special_instructions = validated_data.get('special_instructions', '')
        options_data = validated_data.get('options', [])

        # Calculate final unit price including all selected option/choice price impacts
        total_unit_price = float(base_price)
        for option_data in options_data:
            # Add option-level price impact if any
            total_unit_price += float(option_data.get('price_impact', 0.00))
            # Add individual choice price impacts
            for choice in option_data.get('selected_choices', []):
                total_unit_price += float(choice.get('price_impact', 0.00))

        order_item = OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            quantity=quantity,
            unit_price=total_unit_price,
            special_instructions=special_instructions
        )
        
        for option_data in options_data:
            option_id = option_data.get('option_id')
            option_name = option_data.get('name', '')
            price_impact = option_data.get('price_impact', 0.00)
            selected_choices = option_data.get('selected_choices', [])
            
            order_item_option = OrderItemOption.objects.create(
                order_item=order_item,
                option_name=option_name,
                option_id=option_id,
                price_impact=price_impact,
            )
            
            for choice in selected_choices:
                OrderItemChoices.objects.create(
                    option=order_item_option,
                    choice_id=choice['id'],
                    choice_name=choice['name'],
                    choice_price_impact=choice.get('price_impact', 0.00)
                )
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
            'business', 'delivery_address',
            'special_instructions', 'items', 'delivery_confirm_code'
        ]

    def create(self, validated_data):
        print(f"Creating order with data: {validated_data}")
        items_data = validated_data.pop('items')
        user = validated_data.pop('user')
        customer = CustomerProfile.objects.get(user=user)
        business = validated_data['business']
        
        with transaction.atomic():
            # Create Order
            order = Order.objects.create(
                customer=customer,
                status=Order.Status.ORDER_CREATED,
                **validated_data
            )

            # Create Items and calculate Subtotal
            subtotal_amount = 0
            for item_data in items_data:
                item_serializer = OrderItemCreateSerializer(data=item_data)
                item_serializer.is_valid(raise_exception=True)
                order_item = item_serializer.save(order=order)
                subtotal_amount += float(order_item.unit_price) * int(order_item.quantity)
            
            order.subtotal_amount = subtotal_amount
            order.own_riders = business.own_riders

            if order.own_riders:
                delivery_fee = 0.00
                rider_cash_on_delivery = False
            else:
                # get_distance now returns kilometers
                delivery_distance = order.get_distance()
                if delivery_distance <= 2:
                    delivery_fee = 500
                elif delivery_distance <= 4:
                    delivery_fee = 700
                else:
                    delivery_fee = 1000
                rider_cash_on_delivery = True
            
            order.delivery_fee = delivery_fee
            order.driver_cash_on_delivery = rider_cash_on_delivery
            order.service_fee = 0.00

            if order.driver_cash_on_delivery:
                order.digital_payment_amount = float(subtotal_amount) + float(order.service_fee)
                order.cash_payment_amount = float(delivery_fee)
            else:
                order.digital_payment_amount = float(subtotal_amount) + float(order.service_fee) + float(delivery_fee)
                order.cash_payment_amount = 0.00

            # Paystack Fee Logic
            psp_fee = 0.00
            if order.digital_payment_amount > 0:
                percentage_fee = order.digital_payment_amount * 0.015
                if order.digital_payment_amount > 2500:
                    psp_fee = min(percentage_fee + 100, 2000)
                else:
                    psp_fee = min(percentage_fee, 2000)
            
            order.psp_fee = psp_fee
            order.total_amount = float(order.digital_payment_amount) + float(order.cash_payment_amount)
            order.delivery_confirm_code = generate_delivery_confirm_code()
            order.save()

            # Trigger initial status side effects (timers, notifications)
            
            handle_order_status_change(order.pk, order.status)

        return order

# --- 3. Nested: Product details for Order context ---
# (Using ProductSerializer instead)

class OrderDetailItemSerializer(serializers.ModelSerializer):
    business = BusinessSerializer(read_only=True)
    product = ProductSerializer(read_only=True)
    selected_options = OrderItemOptionSerializer(many=True, read_only=True)

    class Meta:
        model = OrderItem
        fields = ['id','business', 'product', 'quantity', 'unit_price', 'selected_options']

class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderDetailItemSerializer(many=True, read_only=True)
    business_name = serializers.CharField(source='business.name', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'business_name',
            'total_amount', 'status', 'is_assigned', 'order_date', 'created_at', 'updated_at', 'paid_at', 'preparing_at',
            'ready_at', 'delivered_at', 'cancelled_at',
            'items'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'paid_at','accepted_at', 'assigned_at', 'delivered_at', 'cancelled_at']

    # when saving depending on the previous order status we update the corresponding timestamps
    # def update(self, instance, validated_data):
    #     print(f"Updating order {instance.id} with data: {validated_data}")
    #     previous_status = instance.status
    #     instance = super().update(instance, validated_data)
    #     print(f"Previous status: {previous_status}, New status: {instance.status}")
    #     if previous_status != instance.status:
    #         if instance.status == 'accepted':
    #             instance.accepted_at = timezone.now()
    #         elif instance.status == 'preparing':
    #             instance.preparing_at = timezone.now()
    #         elif instance.status == 'ready':
    #             instance.ready_at = timezone.now()
    #         elif instance.status == 'cancelled':
    #             instance.cancelled_at = timezone.now()
    #     instance.save()
    #     return instance