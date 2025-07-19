from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import CustomerProfile, RestaurantStaffProfile, OTP

class SignInSerializer(serializers.Serializer):
    identifier = serializers.CharField(required=True, allow_blank=True)
    password = serializers.CharField(write_only=True)
    user_type = serializers.ChoiceField(choices=['customer', 'driver', 'restaurant_staff'], required=False)
    fcm_token = serializers.CharField(required=False, allow_blank=True)

    def validate(self, data):
        print(data)
        if not data.get('identifier') and not data.get('password'):
            raise serializers.ValidationError("phone number/email or password must be provided.")
        return data

class SignInWithTokenSerializer(serializers.Serializer):
    token = serializers.CharField(required=True, allow_blank=False)

    def validate(self, data):
        if not data.get('token'):
            raise serializers.ValidationError("Token must be provided.")
        return data

class CustomerSignUpSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = get_user_model()
        fields = ['phone_number', 'password', 'user_type', 'first_name', 'last_name', 'fcm_token']
        extra_kwargs = {
            'password': {'write_only': True},
            'user_type': {'default': 'customer'}
        }
    
    def create(self, validated_data):
        User = get_user_model()
        user = User.objects.create_user(
            identifier=validated_data['phone_number'],
            password=validated_data['password'],
            user_type=validated_data.get('user_type', 'customer'),
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            fcm_token=validated_data.get('fcm_token', '')
        )
        # # Create a customer profile if needed
        # CustomerProfile.objects.create(user=user)
        return user

class RestaurantStaffProfileSerializer(serializers.ModelSerializer):
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)
    class Meta:
        model = RestaurantStaffProfile
        fields = ['restaurant', 'role', 'restaurant_name']

class OTPSerializer(serializers.ModelSerializer):
    class Meta:
        model = OTP
        fields = ['otp_code','phone_number']