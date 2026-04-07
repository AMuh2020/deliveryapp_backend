from django.contrib.auth.backends import BaseBackend
from django.contrib.auth import get_user_model
from .models import UserType
from django.db.models import Q



class PhoneNumberOrEmailBackend(BaseBackend):
    """
    Custom authentication backend that allows users to log in using either their phone number or email.
    """
    def authenticate(self, request, identifier=None, password=None, user_type=None , **kwargs):
        User = get_user_model()
        print(f"[AUTH BACKEND] Authentication attempt - Identifier: {identifier}, User Type: {user_type}")
        
        # Validate required parameters
        if not identifier:
            print(f"[AUTH BACKEND ERROR] Identifier not provided in authentication request")
            return None
        if not password:
            print(f"[AUTH BACKEND ERROR] Password not provided in authentication request")
            return None
        if not user_type:
            print(f"[AUTH BACKEND ERROR] User type not provided in authentication request")
            return None
            
        print(f"[AUTH BACKEND] All required parameters provided, proceeding with authentication")
        
        try:
            # if user is a customer or driver, we can authenticate using phone number
            if user_type in [UserType.CUSTOMER, UserType.DRIVER]:
                print(f"[AUTH BACKEND] Authenticating {user_type} with phone number: {identifier}")
                try:
                    user = User.objects.get(phone_number=identifier, user_type=user_type)
                    print(f"[AUTH BACKEND] Found {user_type} with phone number {identifier}: {user.username} (ID: {user.id})")
                except User.DoesNotExist:
                    print(f"[AUTH BACKEND ERROR] No {user_type} found with phone number: {identifier}")
                    return None
                
            # if user is a business staff, we can authenticate using email
            elif user_type == UserType.BUSINESS_STAFF:
                print(f"[AUTH BACKEND] Authenticating restaurant staff with email: {identifier}")
                try:
                    user = User.objects.get(email=identifier, user_type=user_type)
                    print(f"[AUTH BACKEND] Found restaurant staff with email {identifier}: {user.username} (ID: {user.id})")
                except User.DoesNotExist:
                    print(f"[AUTH BACKEND ERROR] No restaurant staff found with email: {identifier}")
                    return None
            else:
                print(f"[AUTH BACKEND ERROR] Invalid user_type provided: {user_type}")
                return None
                
            print(f"[AUTH BACKEND] User found, checking password for: {user.username}")
            
        except User.MultipleObjectsReturned:
            print(f"[AUTH BACKEND ERROR] Multiple users found for identifier: {identifier}, user_type: {user_type}")
            return None
        except Exception as e:
            print(f"[AUTH BACKEND ERROR] Unexpected exception during user lookup: {str(e)}")
            return None
            
        # Check password
        try:
            if user.check_password(password):
                print(f"[AUTH BACKEND] Password check successful for user: {user.username}")
                return user
            else:
                print(f"[AUTH BACKEND ERROR] Invalid password for user: {user.username}")
                return None
        except Exception as e:
            print(f"[AUTH BACKEND ERROR] Error during password check: {str(e)}")
            return None


    def get_user(self, user_id):
        User = get_user_model()
        print(f"[AUTH BACKEND] get_user called with user_id: {user_id}")
        
        try:
            user = User.objects.get(pk=user_id)
            print(f"[AUTH BACKEND] get_user found user: {user.username} (ID: {user.id})")
            return user
        except User.DoesNotExist:
            print(f"[AUTH BACKEND ERROR] No user found with ID: {user_id}")
            return None
        except Exception as e:
            print(f"[AUTH BACKEND ERROR] Error in get_user: {str(e)}")
            return None
        # try:
        #     return User.objects.get(pk=user_id)
        # except User.DoesNotExist:
        #     return None