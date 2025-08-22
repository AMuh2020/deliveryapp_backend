from django.urls import path, include
from .views import apply_discount

urlpatterns = [
    path('orders/<int:order_id>/apply-discount/', apply_discount, name='apply_discount'),
]
