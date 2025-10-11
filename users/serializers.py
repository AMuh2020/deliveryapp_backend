from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import CustomerProfile, RestaurantStaffProfile, OTP

class SignInSerializer(serializers.Serializer):
    identifier = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, required=False)
    user_type = serializers.ChoiceField(choices=['customer', 'driver', 'restaurant_staff'], required=False)
    fcm_token = serializers.CharField(required=False, allow_blank=True)
    token = serializers.CharField(required=False, allow_blank=True)

    def validate(self, data):
        # Either token or (identifier and password) must be provided
        if data.get('token'):
            # If token is provided, we're good
            return data
        elif data.get('identifier') and data.get('password'):
            # If identifier and password are provided, we're good
            return data
        else:
            # Otherwise, raise validation error
            raise serializers.ValidationError("Either token or both identifier and password must be provided.")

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
            fcm_token=validated_data.get('fcm_token', ''),
            # email=validated_data.get('email', ''),
            is_test_user=False # default to False
        )
        # # Create a customer profile if needed
        # CustomerProfile.objects.create(user=user)
        return user

class RestaurantStaffProfileSerializer(serializers.ModelSerializer):
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)
    class Meta:
        model = RestaurantStaffProfile
        fields = ['restaurant', 'role', 'restaurant_name']

class CustomerAccountManagementSerializer(serializers.ModelSerializer):
    """
    Serializer for customer account management - updating profile information
    Note: fcm_token and phone_number cannot be changed through this endpoint
    """
    class Meta:
        model = get_user_model()
        fields = ['first_name', 'last_name','email']
    
    def update(self, instance, validated_data):
        """
        Update customer account information
        """
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance

class OTPSerializer(serializers.ModelSerializer):
    class Meta:
        model = OTP
        fields = ['otp_code','phone_number']