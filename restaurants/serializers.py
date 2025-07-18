from rest_framework import serializers
from .models import Restaurant, MenuItem, MenuCategory, MenuItemOption, OptionChoice
from locations.serializers import AddressSerializer

class RestaurantSerializer(serializers.ModelSerializer):
    restaurant_address = AddressSerializer(read_only=True)
    class Meta:
        model = Restaurant
        fields = '__all__'  # Or list specific fields you want to include
    
    # def to_representation(self, instance):
    #     representation = super().to_representation(instance)
    #     print(f"Instance restaurant_address: {instance.restaurant_address}")
    #     serialized_address = AddressSerializer(instance.restaurant_address).data
    #     print(f"Serialized address: {serialized_address}")
    #     # Add any custom representation logic here if needed
    #     representation['restaurant_address'] = serialized_address
    #     return representation

class OptionChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = OptionChoice
        fields = '__all__'  # Or list specific fields you want to include

class MenuItemOptionSerializer(serializers.ModelSerializer):
    choices = OptionChoiceSerializer(many=True, read_only=True)
    class Meta:
        model = MenuItemOption
        fields = '__all__'  # Or list specific fields you want to include

class MenuCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = '__all__'  # Or list specific fields you want to include

class MenuItemSerializer(serializers.ModelSerializer):
    category = MenuCategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=MenuCategory.objects.all(), 
        source='category', 
        write_only=True,
        required=False
    )
    options = MenuItemOptionSerializer(many=True, read_only=True)

    class Meta:
        model = MenuItem
        fields = '__all__'  # Or list specific fields you want to include
        extra_kwargs = {
            'restaurant': {'required': False}  # Make restaurant optional this is because the restaurant is set in the view at save time
        }