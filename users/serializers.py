from rest_framework import serializers
from django.contrib.auth import get_user_model


class SignInSerializer(serializers.Serializer):
    identifier = serializers.CharField(required=True, allow_blank=True)
    password = serializers.CharField(write_only=True)
    user_type = serializers.ChoiceField(choices=['customer', 'driver', 'restaurant'], required=False)
    fcmtoken = serializers.CharField(required=False, allow_blank=True)

    def validate(self, data):
        if not data.get('identifier') and not data.get('password'):
            raise serializers.ValidationError("phone number/email or password must be provided.")
        return data

class SignInWithTokenSerializer(serializers.Serializer):
    token = serializers.CharField(required=True, allow_blank=False)

    def validate(self, data):
        if not data.get('token'):
            raise serializers.ValidationError("Token must be provided.")
        return data

class CustomerSignUpSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=15, required=True)
    password = serializers.CharField(write_only=True, required=True)
    user_type = serializers.ChoiceField(choices=['customer',], required=True)
    first_name = serializers.CharField(max_length=30, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=30, required=False, allow_blank=True)

    def validate(self, data):
        if not data.get('phone_number') or not data.get('password') or data.get('user_type') != 'customer':
            raise serializers.ValidationError("phone number, password, and user type must be provided.")
        return data