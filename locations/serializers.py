from rest_framework import serializers
from .models import Address
from django.contrib.gis.geos import Point

class AddressSerializer(serializers.ModelSerializer):
    longitude = serializers.FloatField(source='location.x', read_only=True)
    latitude = serializers.FloatField(source='location.y', read_only=True)
    class Meta:
        model = Address
        fields = '__all__'  # Include all fields from the Address model
    
    def validate(self, data):
        # Custom validation logic can be added here if needed
        if not data.get('city') or not data.get('state'):
            raise serializers.ValidationError("City and state are required fields.")
        return data
    
    def create(self, validated_data):
        # p = validated_data.pop('location', None)
        # print(p, p['longitude'], p['latitude'])
        longitude = validated_data.pop('longitude', None)
        latitude = validated_data.pop('latitude', None)
        if longitude and latitude:
            # If location is provided, create a PointField instance
            validated_data['location'] = Point(float(longitude), float(latitude), srid=4326)
        # TODO: use PostGIS for geolocking, can only create addresses in Ilorin
        # for now we will set location to Ilorin
        print("Creating address with data:", validated_data)
        # if the user only has one address, set it as default
        if 'user' in validated_data and Address.objects.filter(user=validated_data['user']).count() == 0:
            validated_data['is_default'] = True
        else:
            validated_data['is_default'] = False
        return super().create(validated_data)