from rest_framework import generics, status
from rest_framework.response import Response
from django.contrib.auth import get_user_model, authenticate, login
from rest_framework.authtoken.models import Token
from .serializers import SignInSerializer, SignInWithTokenSerializer ,CustomerSignUpSerializer, RestaurantStaffProfileSerializer, OTPSerializer, CustomerAccountManagementSerializer
from locations.models import Address
from locations.serializers import AddressSerializer
from .models import RestaurantStaffProfile, CustomerProfile, OTP
from rest_framework.decorators import action
from .helpers import generate_otp_code
from .services import send_otp_code
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.decorators import api_view, permission_classes
from rest_framework.authentication import TokenAuthentication

from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

@method_decorator(csrf_exempt, name='dispatch')
class SignInView(generics.GenericAPIView):
    User = get_user_model()
    serializer_class = SignInSerializer
    authentication_classes = [TokenAuthentication]  # Enable token authentication for this view
    permission_classes = []  # Disable permission checks for this view

    def post(self, request, *args, **kwargs):
        print(f"[AUTH DEBUG] SignInView - Request received - IP: {request.META.get('REMOTE_ADDR')}")
        print(f"[AUTH DEBUG] SignInView - Request data: {request.data}")
        print(f"[AUTH DEBUG] SignInView - Headers: {request.headers}")
        
        try:
            serializer = self.get_serializer(data=request.data)
            if not serializer.is_valid():
                print(f"[AUTH ERROR] SignInView - Serializer validation failed: {serializer.errors}")
                return Response({'message': 'Invalid data provided', 'errors': serializer.errors}, 
                               status=status.HTTP_400_BAD_REQUEST)
                
            print(f"[AUTH DEBUG] SignInView - Validated data: {serializer.validated_data}")
            identifier = serializer.validated_data.get('identifier')
            password = serializer.validated_data.get('password')
            user_type = serializer.validated_data.get('user_type')
            fcm_token = serializer.validated_data.get('fcm_token')
            
            print(f"[AUTH DEBUG] SignInView - Authentication attempt - Identifier: {identifier}, User Type: {user_type}, FCM Token: {fcm_token}")
            
            # Authenticate user using custom backend
            user = authenticate(request, identifier=identifier, password=password, user_type=user_type)
        except Exception as e:
            print(f"[AUTH ERROR] SignInView - Exception during authentication process: {str(e)}")
            return Response({'message': f'Authentication error: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        if user is None:
            print(f"[AUTH ERROR] SignInView - Authentication failed for identifier: {identifier}, user_type: {user_type}")
            # Try to find if the user exists but password is wrong
            try:
                if user_type in ['customer', 'driver']:
                    user_exists = self.User.objects.filter(phone_number=identifier, user_type=user_type).exists()
                elif user_type == 'restaurant_staff':
                    user_exists = self.User.objects.filter(email=identifier, user_type=user_type).exists()
                else:
                    user_exists = False
                
                if user_exists:
                    print(f"[AUTH ERROR] SignInView - User exists but password is incorrect - Identifier: {identifier}, User Type: {user_type}")
                    return Response({'message': 'Invalid password'}, status=status.HTTP_401_UNAUTHORIZED)
                else:
                    print(f"[AUTH ERROR] SignInView - User does not exist - Identifier: {identifier}, User Type: {user_type}")
                    return Response({'message': 'User not found'}, status=status.HTTP_401_UNAUTHORIZED)
            except Exception as e:
                print(f"[AUTH ERROR] SignInView - Error checking user existence: {str(e)}")
                return Response({'message': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

        # Log the user in
        try:
            print(f"[AUTH DEBUG] SignInView - Login successful for user: {user.username} (ID: {user.id})")
            login(request, user)
            print(f"[AUTH DEBUG] SignInView - Login process complete for user: {user.username}")
            
            print(f"[AUTH DEBUG] SignInView - FCM token received: {fcm_token}")
            print(f"[AUTH DEBUG] SignInView - Current user FCM token: {user.fcm_token}")
            
            # Update FCM token if provided
            if fcm_token:
                print(f"[AUTH DEBUG] SignInView - Updating FCM token for user: {user.username}")
                user.fcm_token = fcm_token
                user.save()
                print(f"[AUTH DEBUG] SignInView - FCM token updated to: {user.fcm_token}")
        except Exception as e:
            print(f"[AUTH ERROR] SignInView - Error during login process: {str(e)}")
            return Response({'message': f'Error during login: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # Get or create auth token
        try:
            print(f"[AUTH DEBUG] SignInView - Creating auth token for user: {user.username}")
            token, created = Token.objects.get_or_create(user=user)
            if created:
                print(f"[AUTH DEBUG] SignInView - New token created for user: {user.username}")
            else:
                print(f"[AUTH DEBUG] SignInView - Existing token retrieved for user: {user.username}")
            
            data = {
                'message': 'Sign in successful',
                'auth_token': token.key,
                'user_id': user.id,
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'phone_number': user.phone_number,
                'user_type': user.user_type,
            }
            print(f"[AUTH DEBUG] SignInView - Response data prepared for user: {user.username}")
        except Exception as e:
            print(f"[AUTH ERROR] SignInView - Error creating auth token: {str(e)}")
            return Response({'message': f'Error creating authentication token: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        try:
            if user.user_type == 'customer':
                print(f"[AUTH DEBUG] SignInView - Processing customer profile for user: {user.username}")
                try:
                    customer_profile = CustomerProfile.objects.get(user=user)
                    print(f"[AUTH DEBUG] SignInView - Customer profile found for user: {user.username}")
                except CustomerProfile.DoesNotExist:
                    print(f"[AUTH ERROR] SignInView - Customer profile not found for user: {user.username}")
                    # Create profile if it doesn't exist
                    customer_profile = CustomerProfile.objects.create(user=user)
                    print(f"[AUTH DEBUG] SignInView - Created new customer profile for user: {user.username}")
                
                # Add addresses
                try:
                    addresses = Address.objects.filter(user=user)
                    print(f"[AUTH DEBUG] SignInView - Found {addresses.count()} addresses for customer: {user.username}")
                    # Serialize the addresses
                    address_serializer = AddressSerializer(addresses, many=True)
                    data['addresses'] = address_serializer.data
                except Exception as e:
                    print(f"[AUTH ERROR] SignInView - Error retrieving customer addresses: {str(e)}")
                    data['addresses'] = []
                    
            elif user.user_type == 'restaurant_staff':
                print(f"[AUTH DEBUG] SignInView - Processing restaurant staff profile for user: {user.username}")
                try:
                    # get restaurant profile data
                    profile = RestaurantStaffProfile.objects.get(user=user)
                    print(f"[AUTH DEBUG] SignInView - Restaurant staff profile found for user: {user.username}")
                    profile_serializer = RestaurantStaffProfileSerializer(profile)
                    data['staff_details'] = profile_serializer.data
                except RestaurantStaffProfile.DoesNotExist:
                    print(f"[AUTH ERROR] SignInView - Restaurant staff profile not found for user: {user.username}")
                    return Response({'message': 'Staff profile not found'}, status=status.HTTP_404_NOT_FOUND)
                except Exception as e:
                    print(f"[AUTH ERROR] SignInView - Error retrieving restaurant staff profile: {str(e)}")
                    return Response({'message': f'Error retrieving staff profile: {str(e)}'}, 
                                   status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            print(f"[AUTH DEBUG] SignInView - Final response data: {data}")
            return Response(data, status=status.HTTP_200_OK)
        except Exception as e:
            print(f"[AUTH ERROR] SignInView - Unexpected error in profile processing: {str(e)}")
            return Response({'message': f'Error processing user profile: {str(e)}'}, 
                           status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# sign in with token
class SignInWithTokenView(generics.GenericAPIView):
    User = get_user_model()
    serializer_class = SignInWithTokenSerializer
    # TODO: setup short lived tokens for sign in using JWT and refresh tokens using djangorestframework-simplejwt
    def post(self, request, *args, **kwargs):
        print(f"[AUTH DEBUG] SignInWithTokenView - Request received - IP: {request.META.get('REMOTE_ADDR')}")
        print(f"[AUTH DEBUG] SignInWithTokenView - Headers: {request.headers}")
        print(f"[AUTH DEBUG] SignInWithTokenView - Request data: {request.data}")
        
        # get the token from the header or request data
        token = request.headers.get('Authorization')
        fcm_token = request.data.get('fcm_token')
        print(f"[AUTH DEBUG] SignInWithTokenView - FCM token from request: {fcm_token}")
        
        # Extract token from Authorization header or request data
        if token and token.startswith('Token '):
            token = token.split(' ')[1]
            print(f"[AUTH DEBUG] SignInWithTokenView - Token extracted from Authorization header: {token[:5]}...")
        elif 'token' in request.data:
            token = request.data.get('token')
            print(f"[AUTH DEBUG] SignInWithTokenView - Token extracted from request data: {token[:5]}...")
        else:
            print(f"[AUTH DEBUG] SignInWithTokenView - No token found in Authorization header or request data")
        
        # If token is not provided in headers or data, return an error
        if not token or token == 'null':
            print(f"[AUTH ERROR] SignInWithTokenView - Token is required but was not provided")
            return Response({'detail': 'Token is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        print(f"[AUTH DEBUG] SignInWithTokenView - Attempting to authenticate with token: {token[:5]}...")
        user = None
        try:
            user = Token.objects.get(key=token).user
            print(f"[AUTH DEBUG] SignInWithTokenView - User found: {user.username} (ID: {user.id})")
        except Token.DoesNotExist:
            print(f"[AUTH ERROR] SignInWithTokenView - Invalid token provided: {token[:5]}...")
            return Response({'detail': 'Invalid token'}, status=status.HTTP_401_UNAUTHORIZED)
        except Exception as e:
            print(f"[AUTH ERROR] SignInWithTokenView - Error retrieving user: {str(e)}")
            return Response({'detail': 'An error occurred while retrieving the user'}, 
                           status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        

        try:
            # Log the user in
            print(f"[AUTH DEBUG] SignInWithTokenView - Logging in user: {user.username}")
            login(request, user, backend='users.backends.PhoneNumberOrEmailBackend')
            print(f"[AUTH DEBUG] SignInWithTokenView - User successfully logged in: {user.username}")

            data = {
                'message': 'Sign in successful',
                'auth_token': token,
                'user_id': user.id,
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'phone_number': user.phone_number,
                'user_type': user.user_type,
            }
            print(f"[AUTH DEBUG] SignInWithTokenView - Basic user data prepared for: {user.username}")
            
            # Add user type specific data
            try:
                # if user is a customer, get address
                if user.user_type == 'customer':
                    print(f"[AUTH DEBUG] SignInWithTokenView - Processing customer data for: {user.username}")
                    try:
                        addresses = Address.objects.filter(user=user)
                        print(f"[AUTH DEBUG] SignInWithTokenView - Found {addresses.count()} addresses for customer: {user.username}")
                        # Serialize the addresses
                        address_serializer = AddressSerializer(addresses, many=True)
                        data['addresses'] = address_serializer.data
                    except Exception as addr_error:
                        print(f"[AUTH ERROR] SignInWithTokenView - Error retrieving customer addresses: {str(addr_error)}")
                        data['addresses'] = []
                        
                elif user.user_type == 'restaurant_staff':
                    print(f"[AUTH DEBUG] SignInWithTokenView - Processing restaurant staff data for: {user.username}")
                    try:
                        # get restaurant profile data
                        profile = RestaurantStaffProfile.objects.get(user=user)
                        print(f"[AUTH DEBUG] SignInWithTokenView - Restaurant staff profile found for: {user.username}")
                        profile_serializer = RestaurantStaffProfileSerializer(profile)
                        data['staff_details'] = profile_serializer.data
                    except RestaurantStaffProfile.DoesNotExist:
                        print(f"[AUTH ERROR] SignInWithTokenView - Restaurant staff profile not found for: {user.username}")
                        data['error_message'] = 'Staff profile not found'
                    except Exception as profile_error:
                        print(f"[AUTH ERROR] SignInWithTokenView - Error processing staff profile: {str(profile_error)}")
                        data['error_message'] = f'Error retrieving staff profile: {str(profile_error)}'
            except Exception as user_type_error:
                print(f"[AUTH ERROR] SignInWithTokenView - Error processing user type data: {str(user_type_error)}")
            
            # Process FCM token
            print(f"[AUTH DEBUG] SignInWithTokenView - FCM token from request: {fcm_token}")
            print(f"[AUTH DEBUG] SignInWithTokenView - Current FCM token for user: {user.fcm_token}")
            
            # Update FCM token if provided
            if fcm_token:
                print(f"[AUTH DEBUG] SignInWithTokenView - Updating FCM token for user: {user.username}")
                try:
                    user.fcm_token = fcm_token
                    user.save()
                    print(f"[AUTH DEBUG] SignInWithTokenView - FCM token updated to: {user.fcm_token}")
                except Exception as fcm_error:
                    print(f"[AUTH ERROR] SignInWithTokenView - Failed to update FCM token: {str(fcm_error)}")
            
            print(f"[AUTH DEBUG] SignInWithTokenView - Final response data for user {user.username}: {data}")
            return Response(data, status=status.HTTP_200_OK)
            
        except Exception as e:
            print(f"[AUTH ERROR] SignInWithTokenView - Unexpected error during login process: {str(e)}")
            return Response({'detail': f'An error occurred during login: {str(e)}'}, 
                           status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SignOutView(generics.GenericAPIView):
    User = get_user_model()
    def post(self, request, *args, **kwargs):
        print(f"[AUTH DEBUG] SignOutView - Request received - IP: {request.META.get('REMOTE_ADDR')}")
        print(f"[AUTH DEBUG] SignOutView - Headers: {request.headers}")
        
        user = request.user
        print(f"[AUTH DEBUG] SignOutView - User from request: {user}")
        
        if user.is_authenticated:
            print(f"[AUTH DEBUG] SignOutView - Processing logout for authenticated user: {user.username} (ID: {user.id})")
            try:
                # Clear the FCM token on sign out
                print(f"[AUTH DEBUG] SignOutView - Clearing FCM token for user: {user.username}")
                user.fcm_token = None
                user.save()
                
                # Delete the token to log out the user
                print(f"[AUTH DEBUG] SignOutView - Deleting auth token for user: {user.username}")
                token_count = Token.objects.filter(user=user).count()
                Token.objects.filter(user=user).delete()
                print(f"[AUTH DEBUG] SignOutView - Deleted {token_count} tokens for user: {user.username}")
                
                print(f"[AUTH DEBUG] SignOutView - Successfully logged out user: {user.username}")
                return Response({'message': 'Successfully logged out'}, status=status.HTTP_200_OK)
            except Exception as e:
                print(f"[AUTH ERROR] SignOutView - Error during logout process: {str(e)}")
                return Response({'detail': f'Error during logout: {str(e)}'}, 
                               status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        else:
            print(f"[AUTH ERROR] SignOutView - User not authenticated")
            return Response({'detail': 'User not authenticated'}, status=status.HTTP_401_UNAUTHORIZED)

class CustomerSignUpView(generics.GenericAPIView):
    User = get_user_model()
    serializer_class = CustomerSignUpSerializer

    def post(self, request, *args, **kwargs):
        print(f"Request data for customer sign up: {request.data}")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        print(f"Validated data: {serializer.validated_data}")
        user = serializer.save()
        print(f"User created: {user}")

        customer = CustomerProfile.objects.create(user=user)
        customer.address = None  # Set address to None initially, can be updated later
        customer.save()

        # Create auth token
        token, created = Token.objects.get_or_create(user=user)

        return Response({
            'message': 'Customer sign up successful',
            'auth_token': token.key,
            'user_id': user.id,
            'username': user.username,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'phone_number': user.phone_number,
            'user_type': user.user_type,
        }, status=status.HTTP_201_CREATED)

class CustomerProfileView(generics.GenericAPIView):
    User = get_user_model()
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return Response({'detail': 'User not authenticated'}, status=status.HTTP_401_UNAUTHORIZED)

        # Get the customer profile if user is a customer
        if user.user_type == 'customer':
            try:
                customer_profile = CustomerProfile.objects.get(user=user)
            except CustomerProfile.DoesNotExist:
                return Response({'message': 'Customer profile not found'}, status=status.HTTP_404_NOT_FOUND)
            # get addresses of the customer
            addresses = Address.objects.filter(user=user)
            # Serialize the addresses
            address_serializer = AddressSerializer(addresses, many=True)
            profile_data = {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'phone_number': user.phone_number,
                'user_type': user.user_type,
                'addresses': address_serializer.data,
                'is_test_user': user.is_test_user,
            }
            return Response(profile_data, status=status.HTTP_200_OK)

        return Response({'message': 'Profile not found for this user type'}, status=status.HTTP_404_NOT_FOUND)

    def post(self, request, *args, **kwargs):
        """
        Handle customer account management - updating profile information only
        """
        user = request.user
        
        # Check if user is authenticated and is a customer
        if not user.is_authenticated:
            return Response({'detail': 'User not authenticated'}, status=status.HTTP_401_UNAUTHORIZED)
        
        if user.user_type != 'customer':
            return Response({'message': 'Only customers can use this endpoint'}, status=status.HTTP_403_FORBIDDEN)
        
        # Validate customer profile exists
        try:
            customer_profile = CustomerProfile.objects.get(user=user)
        except CustomerProfile.DoesNotExist:
            return Response({'message': 'Customer profile not found'}, status=status.HTTP_404_NOT_FOUND)
        
        # Serialize and validate the profile data
        serializer = CustomerAccountManagementSerializer(instance=user, data=request.data, partial=True)
        if serializer.is_valid():
            updated_user = serializer.save()
            
            # Get updated addresses
            addresses = Address.objects.filter(user=updated_user)
            address_serializer = AddressSerializer(addresses, many=True)
            
            # Return updated profile data
            profile_data = {
                'id': updated_user.id,
                'username': updated_user.username,
                'email': updated_user.email,
                'first_name': updated_user.first_name,
                'last_name': updated_user.last_name,
                'phone_number': updated_user.phone_number,
                'user_type': updated_user.user_type,
                'addresses': address_serializer.data,
                'message': 'Account updated successfully'
            }
            
            return Response(profile_data, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CustomerAddressView(generics.GenericAPIView):
    """
    API for customer address management - retrieve and delete addresses
    """
    permission_classes = [IsAuthenticated]
    serializer_class = AddressSerializer

    def get(self, request, *args, **kwargs):
        """
        Get all addresses for the authenticated customer
        """
        user = request.user
        
        # Check if user is authenticated and is a customer
        if not user.is_authenticated:
            return Response({'detail': 'User not authenticated'}, status=status.HTTP_401_UNAUTHORIZED)
        
        if user.user_type != 'customer':
            return Response({'message': 'Only customers can access this endpoint'}, status=status.HTTP_403_FORBIDDEN)
        
        # Get all addresses for the customer
        addresses = Address.objects.filter(user=user)
        serializer = AddressSerializer(addresses, many=True)
        
        return Response({
            'addresses': serializer.data,
            'count': addresses.count()
        }, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        """
        Create a new address for the authenticated customer
        """
        user = request.user
        
        # Check if user is authenticated and is a customer
        if not user.is_authenticated:
            return Response({'detail': 'User not authenticated'}, status=status.HTTP_401_UNAUTHORIZED)
        
        if user.user_type != 'customer':
            return Response({'message': 'Only customers can access this endpoint'}, status=status.HTTP_403_FORBIDDEN)
        
        # Create a new address for the authenticated user
        serializer = AddressSerializer(data=request.data)
        if serializer.is_valid():
            address = serializer.save(user=user)
            
            # Get all addresses after creation
            addresses = Address.objects.filter(user=user)
            address_serializer = AddressSerializer(addresses, many=True)
            
            return Response({
                'message': 'Address created successfully',
                'created_address': AddressSerializer(address).data,
                'addresses': address_serializer.data,
                'count': addresses.count()
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        """
        Delete a specific address belonging to the authenticated customer
        """
        user = request.user
        
        # Check if user is authenticated and is a customer
        if not user.is_authenticated:
            return Response({'detail': 'User not authenticated'}, status=status.HTTP_401_UNAUTHORIZED)
        
        if user.user_type != 'customer':
            return Response({'message': 'Only customers can access this endpoint'}, status=status.HTTP_403_FORBIDDEN)
        
        # Get the address ID from request data
        address_id = request.data.get('address_id')
        if not address_id:
            return Response({'message': 'address_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Get the address belonging to the user
            address = Address.objects.get(id=address_id, user=user)
        except Address.DoesNotExist:
            return Response({'message': 'Address not found or does not belong to you'}, status=status.HTTP_404_NOT_FOUND)
        
        # Check if this is the default address and if user has other addresses
        if address.is_default:
            other_addresses = Address.objects.filter(user=user).exclude(id=address_id)
            if other_addresses.exists():
                # Set another address as default before deleting this one
                other_addresses.first().is_default = True
                other_addresses.first().save()
        
        # Store address info for response
        address_info = {
            'id': address.id,
            'address_name': address.address_name,
            'street_address': address.street_address,
            'city': address.city,
            'state': address.state
        }
        
        # Delete the address
        address.delete()
        
        # Get updated addresses
        remaining_addresses = Address.objects.filter(user=user)
        address_serializer = AddressSerializer(remaining_addresses, many=True)
        
        return Response({
            'message': 'Address deleted successfully',
            'deleted_address': address_info,
            'addresses': address_serializer.data,
            'count': remaining_addresses.count()
        }, status=status.HTTP_200_OK)


# TODO: Driver sign up view
# TODO: send paystack recipient request and get recipient code

# TODO: Restaurant sign up view
# class RestaurantSignUpView(generics.GenericAPIView):
#     User = get_user_model()
#     serializer_class = RestaurantSignUpSerializer  # Assuming you have a serializer for restaurant sign up

#     def post(self, request, *args, **kwargs):
#         serializer = self.get_serializer()

# possibly switch this to a model view
class OTPView(viewsets.ViewSet):
    def list(self, request, *args, **kwargs):
        return Response({'message': 'OTP view is working'}, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=['post'])
    def request(self, request, *args, **kwargs):
        print(f"Request data for OTP: {request.data}")
        # generate OTP function
        otp_code = generate_otp_code()
        request.data['otp_code'] = otp_code
        print(f"Generated OTP code: {otp_code}")
        otp = OTPSerializer(request.data).data

        # first check if the phone number is already registered
        if get_user_model().objects.filter(phone_number=otp['phone_number']).exists():
            print(f"Phone number {otp['phone_number']} is already registered.")
            return Response({'error': 'Phone number is already registered'}, status=status.HTTP_400_BAD_REQUEST)
        
        # check if there is an active OTP for the phone number
        existing_otp = OTP.objects.filter(phone_number=otp['phone_number'], status__in=[OTP.OTPStatus.SENT, OTP.OTPStatus.VERIFIED]).first()
        if existing_otp and existing_otp.created_at >= timezone.now() - timezone.timedelta(minutes=10):
            print(f"An OTP has already been sent to {otp['phone_number']} within the last 10 minutes.")
            return Response({'status': 'code_active', 'message': 'An OTP has already been sent to this phone number'}, status=status.HTTP_200_OK)

        print(f"OTP data: {otp}")
        print(f"DEBUG: Sending OTP code {otp['otp_code']} to phone number {otp['phone_number']}")
        
        

        OTP.objects.create(
            otp_code=otp['otp_code'],
            # phone_number=data.phone_number,
            phone_number='234' + otp['phone_number'],  # For testing, replace with actual phone number
        )
        # send OTP function
        if not send_otp_code(otp['otp_code'], otp['phone_number']):
            # set status to failed to send
            otp_obj = OTP.objects.get(phone_number='234' + otp['phone_number'], otp_code=otp['otp_code'])
            otp_obj.status = OTP.OTPStatus.FAILED_TO_SEND
            otp_obj.save()
            print(f"Failed to send OTP code {otp['otp_code']} to phone number {otp['phone_number']}")
            return Response({'status': 'error', 'message': 'Failed to send OTP code'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        else:
            # set status to sent
            otp_obj = OTP.objects.get(phone_number='234' + otp['phone_number'], otp_code=otp['otp_code'])
            otp_obj.status = OTP.OTPStatus.SENT
            otp_obj.save()
            print(f"OTP code {otp['otp_code']} sent successfully to phone number {otp['phone_number']}")
        print("OTP code sent successfully")
        # TODO: Make a transaction, to log OTP API cost
        # return success response
        return Response({'status': 'success', 'message': 'OTP sent successfully'}, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'])
    def verify(self, request, *args, **kwargs):
        print(f"Request data for OTP verification: {request.data}")
        # phone_number = request.data.get('phone_number')
        # otp_code = request.data.get('otp_code')
        otp = OTPSerializer(request.data).data
        
        # get latest otp code related to phone_number.
        otp_obj = OTP.objects.get(
            # phone_number=otp['phone_number'],
            phone_number='234' + otp['phone_number'],  # For testing, replace with actual phone number
            status=OTP.OTPStatus.SENT
        )
        print(f"DEBUG: OTP object retrieved: {otp_obj}")
        print(f"DEBUG: OTP code from request: {otp['otp_code']}, OTP code from object: {otp_obj.otp_code}")
        # check if otp code matches and timestamp is within 10 minutes
        if otp['otp_code'] == otp_obj.otp_code and otp_obj.created_at >= timezone.now() - timezone.timedelta(minutes=10):
            print('successful verification')
            return Response({'message':'OTP verified successfully'}, status=status.HTTP_200_OK)
        elif otp['otp_code'] == otp_obj.otp_code:
            # correct code but timed out
            # set status to verification failed
            otp_obj.status = OTP.OTPStatus.VERIFICATION_FAILED
            otp_obj.save()
            print('OTP timed out')
            return Response({'message':'OTP timed out, Request a new OTP'}, status=status.HTTP_400_BAD_REQUEST)
        elif otp['otp_code'] != otp_obj.otp_code:
            # incorrect code
            print('Incorrect OTP code')
            return Response({'message':'Incorrect OTP code'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            # any other case
            # set status to verification failed
            otp_obj.status = OTP.OTPStatus.VERIFICATION_FAILED
            otp_obj.save()
            print('unsuccessful verification')
            return Response({'message':'Invalid OTP code'}, status=status.HTTP_400_BAD_REQUEST)

from orders.messages import send_push_message
# fcm test trigger
@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def send_fcm_test(request, uuid=None):
    # get the user from uuid
    user = get_user_model().objects.get(id=uuid)
    success = send_push_message(
        {
            "title": "FCM test message",
            "type": "This is a test message",
            "order_id": '1',
            "status": "test"
        },
        user.fcm_token,
        {
            'title': 'FCM test message',
            'body': 'This is a test message',
        },
        bulk=False
    )
    if not success:
        print(f"Failed to send FCM test message to user: {user}")
        return Response({'status': 'error', 'message': 'Failed to send FCM test message'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    print(f"Sending FCM test message to user: {user}")
    return Response({'status': 'success', 'message': 'FCM test message sent successfully'}, status=status.HTTP_200_OK)

@api_view(['GET'])
@permission_classes([IsAuthenticated, IsAdminUser])
def send_sms_test(request, phone_number=None):
    if not phone_number:
        return Response({'status': 'error', 'message': 'Phone number is required'}, status=status.HTTP_400_BAD_REQUEST)
    
    # generate OTP code
    otp_code = generate_otp_code()
    print(f"Generated OTP code: {otp_code}")
    
    # send OTP code via SMS
    if not send_otp_code(otp_code, phone_number):
        print(f"Failed to send OTP code {otp_code} to phone number {phone_number}")
        return Response({'status': 'error', 'message': 'Failed to send SMS test message'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    print(f"SMS test message sent successfully to phone number: {phone_number}")
    return Response({'status': 'success', 'message': 'SMS test message sent successfully'}, status=status.HTTP_200_OK)