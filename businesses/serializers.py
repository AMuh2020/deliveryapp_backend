from rest_framework import serializers
from .models import Business, RestaurantProfile, RetailProfile
from locations.serializers import AddressSerializer

class RestaurantProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = RestaurantProfile
        fields = '__all__'

class RetailProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = RetailProfile
        fields = '__all__'

class BusinessSerializer(serializers.ModelSerializer):
    address = AddressSerializer(read_only=True)
    restaurant_profile = RestaurantProfileSerializer(read_only=True)
    retail_profile = RetailProfileSerializer(read_only=True)

    class Meta:
        model = Business
        fields = '__all__'
