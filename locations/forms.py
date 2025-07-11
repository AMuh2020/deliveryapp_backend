# your_app_name/forms.py
from django import forms
from django.contrib.gis.geos import Point
from .models import Address # Import your Address model

class AddressAdminForm(forms.ModelForm):
    # These are temporary fields for input in the admin.
    # They are not directly saved to the database.
    latitude = forms.DecimalField(
        max_digits=13, decimal_places=10, required=False,
        help_text="Latitude (e.g., 34.052235). Leave blank if using map picker."
    )
    longitude = forms.DecimalField(
        max_digits=13, decimal_places=10, required=False,
        help_text="Longitude (e.g., -118.243683). Leave blank if using map picker."
    )

    class Meta:
        model = Address
        # Include all fields from your Address model
        # You might exclude 'location' from direct display if you prefer only lat/long input
        fields = '__all__' 

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # If editing an existing Address, pre-fill latitude and longitude from the PointField
        if self.instance and self.instance.location:
            self.initial['latitude'] = self.instance.location.y
            self.initial['longitude'] = self.instance.location.x

    def clean(self):
        cleaned_data = super().clean()
        print(f"Cleaning data initial: {cleaned_data}")
        latitude = cleaned_data.get('latitude')
        longitude = cleaned_data.get('longitude')
        print(f"Cleaning data: latitude={latitude}, longitude={longitude}, instance={self.instance.location}")
        # Only process if both latitude and longitude are provided
        if latitude is not None and longitude is not None:
            print(f"Creating Point with latitude={latitude}, longitude={longitude}")
            # IMPORTANT: Point takes (longitude, latitude) as (X, Y)
            try:
                point = Point(float(longitude), float(latitude), srid=4326)
                cleaned_data['location'] = point # Assign the created Point to the 'location' field
            except Exception as e:
                raise forms.ValidationError(f"Invalid Latitude/Longitude: {e}")
        elif cleaned_data.get('location'):
            # If location is provided, use it directly
            print("Using existing location from cleaned data.")
            pass
        elif self.instance and self.instance.location:
            print("No lat/long provided, but existing location found.")
            # If lat/long fields were cleared, but original object had a location, set it to None
            # cleaned_data['location'] = self.instance.location
            pass
        else:
            print("No lat/long provided and no existing location found.")
            # If no lat/long provided and no existing location, keep location as None
            cleaned_data['location'] = None

        print(f"Cleaned data: {cleaned_data['location']}")
        # You might add validation here to ensure at least lat/long OR another address field is present
        if not cleaned_data.get('street_address') and (latitude is None or longitude is None):
             # Example: Require at least a street address or lat/long
            # raise forms.ValidationError("Either Street Address or Latitude/Longitude must be provided.")
            pass # Or implement your specific validation

        return cleaned_data