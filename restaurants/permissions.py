# permissions.py
from rest_framework.permissions import BasePermission
from users.models import RestaurantStaffProfile

class IsRestaurantStaff(BasePermission):
    """
    Custom permission to only allow restaurant staff or admin to access restaurant data.
    """
    def has_object_permission(self, request, view, obj):
        # Allow admin users
        if request.user.is_staff or request.user.is_superuser:
            return True
        
        # obj is the Restaurant instance
        try:
            RestaurantStaffProfile.objects.get(user=request.user, restaurant=obj)
            return True
        except RestaurantStaffProfile.DoesNotExist:
            return False

class IsRestaurantStaffByPk(BasePermission):
    """
    For actions where we get restaurant_id from URL pk parameter.
    Allow restaurant staff or admin users.
    """
    def has_permission(self, request, view):
        # Allow admin users
        if request.user.is_staff or request.user.is_superuser:
            return True
        
        restaurant_pk = view.kwargs.get('pk')
        if not restaurant_pk:
            return False
        try:
            RestaurantStaffProfile.objects.get(user=request.user, restaurant_id=restaurant_pk)
            return True
        except RestaurantStaffProfile.DoesNotExist:
            return False