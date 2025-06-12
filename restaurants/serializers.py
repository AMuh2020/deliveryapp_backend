from rest_framework import serializers
from .models import Restaurant, MenuItem, MenuCategory, MenuItemOption, OptionChoice

class RestaurantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Restaurant
        fields = '__all__'  # Or list specific fields you want to include

class MenuCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = '__all__'  # Or list specific fields you want to include

class MenuItemSerializer(serializers.ModelSerializer):
    category = MenuCategorySerializer(read_only=True)

    class Meta:
        model = MenuItem
        fields = '__all__'  # Or list specific fields you want to include

class MenuItemOptionSerializer(serializers.ModelSerializer):
    choices = serializers.PrimaryKeyRelatedField(many=True, queryset=OptionChoice.objects.all())

    class Meta:
        model = MenuItemOption
        fields = '__all__'  # Or list specific fields you want to include

class OptionChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = OptionChoice
        fields = '__all__'  # Or list specific fields you want to include