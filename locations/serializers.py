from rest_framework import serializers
from .models import Address

class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = '__all__'  # Include all fields from the Address model
    
    def validate(self, data):
        # Custom validation logic can be added here if needed
        if not data.get('city') or not data.get('state'):
            raise serializers.ValidationError("City and state are required fields.")
        return data
    
    def create(self, validated_data):
        # TODO: use PostGIS for geolocking, can only create addresses in Ilorin
        # for now we will set location to Ilorin
        print("Creating address with data:", validated_data)
        # if the user only has one address, set it as default
        if 'user' in validated_data and Address.objects.filter(user=validated_data['user']).count() == 0:
            validated_data['is_default'] = True
        else:
            validated_data['is_default'] = False
        return super().create(validated_data)