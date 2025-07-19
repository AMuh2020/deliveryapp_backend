from rest_framework import serializers
from .models import Restaurant, MenuItem, MenuCategory, MenuItemOption, OptionChoice, Cuisine
from locations.serializers import AddressSerializer


class CuisineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cuisine
        fields = '__all__'  # Or list specific fields you want to include

class RestaurantSerializer(serializers.ModelSerializer):
    restaurant_address = AddressSerializer(read_only=True)
    # For reading - show all related cuisines
    cuisines = CuisineSerializer(many=True, read_only=True)

    # For writing - accept list of cuisine IDs
    cuisine_ids = serializers.PrimaryKeyRelatedField(
        queryset=Cuisine.objects.all(),
        many=True,
        write_only=True,
        source='cuisines',
        required=False
    )
    
    class Meta:
        model = Restaurant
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

class CuisineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cuisine
        fields = '__all__'  # Or list specific fields you want to include
        