from django.urls import path, include
from .views import apply_discount

urlpatterns = [
    path('apply_discount/', apply_discount, name='apply_discount'),
]
