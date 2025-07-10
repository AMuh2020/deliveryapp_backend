from django.contrib.auth.backends import BaseBackend
from django.contrib.auth import get_user_model
from django.db.models import Q



class PhoneNumberOrEmailBackend(BaseBackend):
    """
    Custom authentication backend that allows users to log in using either their phone number or email.
    """
    def authenticate(self, request, identifier=None, password=None, user_type=None , **kwargs):
        User = get_user_model()
        print(f"Authenticating user with identifier: {identifier}, user_type: {user_type}")
        if not identifier or not password or not user_type:
            print("Identifier, password, and user_type must be provided.")
            return None
        print("good")
        try:
            # if user is a customer or driver, we can authenticate using phone number
            if user_type in ['customer', 'driver']:
                print(f"Authenticating {user_type} with phone number: {identifier}")
                user = User.objects.get(phone_number=identifier,user_type=user_type)
            # if user is a restaurant, we can authenticate using email
            elif user_type == 'restaurant_staff':
                print(f"Authenticating restaurant with email: {identifier}")
                user = User.objects.get(email=identifier, user_type=user_type)
                print(f"User found: {user}")
            else:
                print("else return")
                return None
            print("testing, dk")
        except User.DoesNotExist:
            print("doesnt exist")
            # print(user)
            return None
        except User.MultipleObjectsReturned:
            print('multiple objects')
            print(user)
            return None
        except Exception as e:
            print(e)
            return None
        if user.check_password(password):
            return user
        print("reached end")
        return None


    def get_user(self, user_id):
        User = get_user_model()
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None