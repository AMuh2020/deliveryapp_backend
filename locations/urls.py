# from rest_framework import routers
from .views import AddressView
from django.urls import path, re_path
urlpatterns = [
    path('addresses/', AddressView.as_view(), name='address-list'),
    # Add more paths for other address-related views if needed
    
]