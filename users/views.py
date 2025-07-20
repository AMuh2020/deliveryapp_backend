from rest_framework import generics, status
from rest_framework.response import Response
from django.contrib.auth import get_user_model, authenticate, login
from rest_framework.authtoken.models import Token
from .serializers import SignInSerializer, SignInWithTokenSerializer ,CustomerSignUpSerializer, RestaurantStaffProfileSerializer, OTPSerializer
from locations.models import Address
from locations.serializers import AddressSerializer
from .models import RestaurantStaffProfile, CustomerProfile, OTP
from rest_framework.decorators import action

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
            # 'customer_id': customer_profile,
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
            }
            return Response(profile_data, status=status.HTTP_200_OK)

        return Response({'message': 'Profile not found for this user type'}, status=status.HTTP_404_NOT_FOUND)


# TODO: Driver sign up view
# TODO: send paystack recipient request and get recipient code

# TODO: Restaurant sign up view
# class RestaurantSignUpView(generics.GenericAPIView):
#     User = get_user_model()
#     serializer_class = RestaurantSignUpSerializer  # Assuming you have a serializer for restaurant sign up

#     def post(self, request, *args, **kwargs):
#         serializer = self.get_serializer()

# possibly switch this to a model view
class OTPViews(generics.GenericAPIView):
    def get(self, request, *args, **kwargs):
        pass
    
    @action(detail=False, methods=['post'], url_path='otp-create')
    def create_otp(self, request, *args, **kwargs):
        # phone_number = request.get.data('phone_number')
        data = OTPSerializer(request.data).data
        # gen OTP function
        otp_code = generate_otp_code()

        OTP.objects.create(
            otp_code=otp_code,
            phone_number=data.phone_number,
        )
        # send OTP function
        send_otp_code(otp_code, data.phone_number)
        return Response({'message':'OTP sent succesfully'}, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=['post'], url_path='otp-verify')
    def verify_otp(self, request, *args, **kwargs):
        # phone_number = request.data.get('phone_number')
        # otp_code = request.data.get('otp_code')
        data = OTPSerializer(request.data).data
        
        # get latest otp code related to phone_number.
        otp_obj = OTP.objects.get(
            phone_number=data.phone_number,
        )

        if data.otp_code == otp_obj.otp_code:
            print('succesful verification')
            return Response({'message':'OTP verified successfully'}, status=status.HTTP_200_OK)
        else:
            print('unsuccesful verification')
            return Response({'message':'Invalid OTP code'}, status=status.HTTP_400_BAD_REQUEST)

        


