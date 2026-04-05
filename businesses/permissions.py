from rest_framework.permissions import BasePermission
from users.models import BusinessStaffProfile

class IsBusinessStaff(BasePermission):
    """
    Custom permission to only allow business staff or admin to access business data.
    """
    def has_object_permission(self, request, view, obj):
        # Allow admin users
        if request.user.is_staff or request.user.is_superuser:
            return True
        
        # obj is the Business instance
        try:
            BusinessStaffProfile.objects.get(user=request.user, business=obj)
            return True
        except BusinessStaffProfile.DoesNotExist:
            return False

class IsBusinessStaffByPk(BasePermission):
    """
    For actions where we get business_id from URL pk parameter.
    Allow business staff or admin users.
    """
    def has_permission(self, request, view):
        # Allow admin users
        if request.user.is_staff or request.user.is_superuser:
            return True
        
        business_pk = view.kwargs.get('pk')
        if not business_pk:
            return False
        try:
            BusinessStaffProfile.objects.get(user=request.user, business_id=business_pk)
            return True
        except BusinessStaffProfile.DoesNotExist:
            return False
