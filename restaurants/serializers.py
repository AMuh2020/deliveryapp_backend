from rest_framework import serializers
from .models import Restaurant, MenuItem, MenuCategory, MenuItemOption, OptionChoice
from locations.serializers import AddressSerializer

class RestaurantSerializer(serializers.ModelSerializer):
    restaurant_address = serializers.PrimaryKeyRelatedField(
        read_only=True,
        help_text="Primary key of the restaurant's address"
    )
    class Meta:
        model = Restaurant
        fields = '__all__'  # Or list specific fields you want to include
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        # Add any custom representation logic here if needed
        representation['restaurant_address'] = AddressSerializer(instance.restaurant_address).data
        return representation

class MenuCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = '__all__'  # Or list specific fields you want to include

class MenuItemSerializer(serializers.ModelSerializer):
    category = MenuCategorySerializer(read_only=True)

    class Meta:
        model = MenuItem
        fields = '__all__'  # Or list specific fields you want to include
class OptionChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = OptionChoice
        fields = '__all__'  # Or list specific fields you want to include

class MenuItemOptionSerializer(serializers.ModelSerializer):
    choices = OptionChoiceSerializer(many=True, read_only=True)

    class Meta:
        model = MenuItemOption
        fields = '__all__'  # Or list specific fields you want to include

