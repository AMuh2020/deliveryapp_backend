from rest_framework import serializers
from django.contrib.auth import get_user_model
from users.models import RestaurantStaffProfile

User = get_user_model()

class RestaurantStaffUserSerializer(serializers.ModelSerializer):
    """Serializer for managing restaurant staff user accounts"""
    role = serializers.CharField(required=False, default='staff')
    restaurant_id = serializers.IntegerField(write_only=True)
    restaurant_name = serializers.CharField(source='restaurantstaffprofile.restaurant.name', read_only=True)
    staff_role = serializers.CharField(source='restaurantstaffprofile.role', read_only=True)
    
    class Meta:
        model = User
        fields = ['id', 'email', 'password', 'first_name', 'last_name', 
                 'restaurant_id', 'role', 'restaurant_name', 'staff_role', 'created_at']
        extra_kwargs = {
            'password': {'write_only': True},
            'created_at': {'read_only': True},
            'id': {'read_only': True}
        }
    
    def create(self, validated_data):
        """Create a new restaurant staff user with profile"""
        restaurant_id = validated_data.pop('restaurant_id')
        role = validated_data.pop('role', 'staff')

        # add the fields that are required for creating a user but missing here
        if 'username' not in validated_data:
            validated_data['username'] = validated_data['email']
        if 'phone_number' not in validated_data:
            # random stuff thats unique == 15 chars
            validated_data['phone_number'] = restaurant_id + validated_data['email'][:5] + '12345'        
        # Create user with restaurant_staff type
        validated_data['user_type'] = 'restaurant_staff'
        user = User.objects.create_user(
            identifier=validated_data['email'],
            **validated_data
        )
        
        # Create staff profile
        from restaurants.models import Restaurant
        restaurant = Restaurant.objects.get(id=restaurant_id)
        RestaurantStaffProfile.objects.create(
            user=user,
            restaurant=restaurant,
            role=role
        )
        
        return user

class PasswordChangeSerializer(serializers.Serializer):
    """Serializer for password change"""
    new_password = serializers.CharField(required=True, write_only=True)