# your_app_name/admin.py
from django.contrib import admin
# If you want the map widget in addition to lat/long inputs:
from django.contrib.gis.admin import GISModelAdmin # Or GISModelAdmin if not using OSM
from .models import Address, DriverLocation
from .forms import AddressAdminForm # Import your custom form

@admin.register(Address)
class AddressAdmin(GISModelAdmin): # Use admin.ModelAdmin, not OSMGeoAdmin, if you just want text fields
    form = AddressAdminForm # Tell the admin to use your custom form

    # Display these fields in the admin list view
    list_display = ('street_address', 'city', 'latitude', 'longitude', 'user', 'is_default')

    # Add the custom latitude and longitude fields to the fieldsets
    # This dictates the order and grouping of fields in the add/change form
    fieldsets = (
        ('Address Details', {
            'fields': (
                ('street_address', 'address_name'), # Custom fields for street address and name
                ('city', 'state', 'postal_code'),
                'country',
            ),
        }),
        ('Geospatial Data (Enter Latitude/Longitude)', {
            'fields': (
                ('latitude', 'longitude'), # Your custom fields
                'location', # Keep this if you want to see the generated Point object or if OSMGeoAdmin is used
            ),
        }),
        ('Association', {
            'fields': ('user', 'is_default'),
        }),
    )

    # If you explicitly want to exclude the 'location' field from showing up raw,
    # and only rely on your custom lat/long fields:
    # exclude = ('location',) # Only if you're sure you want to hide the raw PointField input
    
    # If you also want the interactive map widget (in addition to your text fields):
    # class AddressAdmin(OSMGeoAdmin): # Change base class from admin.ModelAdmin
    #    form = AddressAdminForm
    #    # OSMGeoAdmin automatically handles 'location' field, so ensure it's in fields or fieldsets.
    #    # It will render a map picker for the 'location' field.
    #    # You'd still want your custom lat/long fields if you want manual entry too.

admin.site.register(DriverLocation, admin.ModelAdmin)  # Register DriverLocation with default ModelAdmin