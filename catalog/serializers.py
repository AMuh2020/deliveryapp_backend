from rest_framework import serializers
from .models import Category, Product, RestaurantMenuExt, RetailInventoryExt, Option, OptionChoice
from businesses.models import Business

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = '__all__'

class OptionChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = OptionChoice
        fields = '__all__'

class OptionSerializer(serializers.ModelSerializer):
    choices = OptionChoiceSerializer(many=True, read_only=True)
    class Meta:
        model = Option
        fields = '__all__'

class RestaurantMenuExtSerializer(serializers.ModelSerializer):
    class Meta:
        model = RestaurantMenuExt
        fields = '__all__'

class RetailInventoryExtSerializer(serializers.ModelSerializer):
    class Meta:
        model = RetailInventoryExt
        fields = '__all__'

class ProductSerializer(serializers.ModelSerializer):
    restaurant_ext = RestaurantMenuExtSerializer(read_only=True)
    retail_ext = RetailInventoryExtSerializer(read_only=True)
    options = OptionSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = '__all__'
