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

class SignInView(generics.GenericAPIView):
    User = get_user_model()
    serializer_class = SignInSerializer

    def post(self, request, *args, **kwargs):
        print(f"Request data for sign in: {request.data}")
        # print(f"Request data for sign in: {request.data}")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # print(f"Validated data: {serializer.validated_data}")
        identifier = serializer.validated_data.get('identifier')
        password = serializer.validated_data.get('password')
        user_type = serializer.validated_data.get('user_type')
        fcm_token = serializer.validated_data.get('fcm_token')
        print(f"SIgn IN fcm_token: {fcm_token}")
        # print(f"Identifier: {identifier}, Password: {password}, User Type: {user_type}, FCM Token: {fcmtoken}")
        # Authenticate user using custom backend
        user = authenticate(request, identifier=identifier, password=password, user_type=user_type)

        if user is None:
            return Response({'message': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

        # Log the user in
        login(request, user)
        print(f"fcm_token: {fcm_token}")
        print(f"user fcmtoken: {user.fcm_token}")
        
        # Update FCM token if provided
        if fcm_token:
            print("changing fcm token")
            user.fcm_token = fcm_token
            user.save()

        # Get or create auth token
        token, created = Token.objects.get_or_create(user=user)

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
        if user.user_type == 'customer':
            # try:
            #     customer_profile = CustomerProfile.objects.get(user=user)
            # except CustomerProfile.DoesNotExist:
            #     return Response({'message': 'Customer profile not found'}, status=status.HTTP_404_NOT_FOUND)
            # Add addresses
            addresses = Address.objects.filter(user=user)
            # Serialize the addresses
            address_serializer = AddressSerializer(addresses, many=True)
            data['addresses'] = address_serializer.data
        elif user.user_type == 'restaurant_staff':
            # get restaurant profile data
            profile = RestaurantStaffProfile.objects.get(user=user)
            profile_serializer = RestaurantStaffProfileSerializer(profile)
            data['staff_details'] = profile_serializer.data
        print(data)
        return Response(data, status=status.HTTP_200_OK)


# sign in with token
class SignInWithTokenView(generics.GenericAPIView):
    User = get_user_model()
    serializer_class = SignInWithTokenSerializer
    # TODO: setup short lived tokens for sign in using JWT and refresh tokens using djangorestframework-simplejwt
    def post(self, request, *args, **kwargs):
        # get the token from the header or request data
        token = request.headers.get('Authorization')
        fcm_token = request.data.get('fcm_token')
        print(f"Sign in with token fcm_token: {fcm_token}")
        if token and token.startswith('Token '):
            token = token.split(' ')[1]
        elif 'token' in request.data:
            token = request.data.get('token')
        
        # If token is not provided in headers or data, return an error
        if not token or token == 'null':
            return Response({'detail': 'Token is required'}, status=status.HTTP_400_BAD_REQUEST)
        print(f"Token: {token}")
        user = None
        try:
            user = Token.objects.get(key=token).user
            print(f"User found: {user}")
        except Token.DoesNotExist:
            return Response({'detail': 'Invalid token'}, status=status.HTTP_401_UNAUTHORIZED)
        except Exception as e:
            print(f"Error retrieving user: {e}")
            return Response({'detail': 'An error occurred while retrieving the user'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        

        # Log the user in
        login(request, user, backend='users.backends.PhoneNumberOrEmailBackend')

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
        # if user is a customer, get address
        if user.user_type == 'customer':
            addresses = Address.objects.filter(user=user)
            # Serialize the addresses
            address_serializer = AddressSerializer(addresses, many=True)
            print(f"Addresses found: {address_serializer.data}")
            data['addresses'] = address_serializer.data
        elif user.user_type == 'restaurant_staff':
            # get restaurant profile data
            profile = RestaurantStaffProfile.objects.get(user=user)
            profile_serializer = RestaurantStaffProfileSerializer(profile)
            data['staff_details'] = profile_serializer.data
        
        print(f"fcm_token: {fcm_token}")
        print(f"user fcmtoken: {user.fcm_token}")
        # Update FCM token if provided
        if fcm_token:
            print("changing fcm token")
            user.fcm_token = fcm_token
            user.save()
        print(f"user fcmtoken: {user.fcm_token}")
        return Response(data, status=status.HTTP_200_OK)


class SignOutView(generics.GenericAPIView):
    User = get_user_model()
    def post(self, request, *args, **kwargs):
        user = request.user
        if user.is_authenticated:
            # Clear the FCM token on sign out
            user.fcm_token = None
            user.save()
            # Delete the token to log out the user
            Token.objects.filter(user=user).delete()
            return Response({'message': 'Successfully logged out'}, status=status.HTTP_200_OK)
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