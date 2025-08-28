# from rest_framework import routers
from .views import AddressView, AddressManagementView
from django.urls import path, re_path
urlpatterns = [
    path('addresses/', AddressView.as_view(), name='address-list'),
    path('addresses/<int:address_id>/delete/', AddressManagementView.as_view(), name='address-delete'),
    # Add more paths for other address-related views if needed
]