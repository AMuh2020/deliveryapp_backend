from rest_framework import generics, status
from rest_framework.response import Response
from django.contrib.auth import get_user_model, authenticate, login
from rest_framework.authtoken.models import Token
from .serializers import SignInSerializer, SignInWithTokenSerializer ,CustomerSignUpSerializer



class SignInView(generics.GenericAPIView):
    serializer_class = SignInSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        identifier = serializer.validated_data.get('identifier')
        password = serializer.validated_data.get('password')
        user_type = serializer.validated_data.get('user_type')
        fcmtoken = serializer.validated_data.get('fcmtoken')
        print(f"Identifier: {identifier}, Password: {password}, User Type: {user_type}, FCM Token: {fcmtoken}")

        user = authenticate(request, identifier=identifier, password=password, user_type=user_type)

        if user is None:
            return Response({'message': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

        # Log the user in
        login(request, user)

        # Update FCM token if provided
        if fcmtoken:
            user.fcmtoken = fcmtoken
            user.save()

        # Get or create auth token
        token, created = Token.objects.get_or_create(user=user)

        return Response({
            'message': 'Sign in successful',
            'auth_token': token.key,
            'user_id': user.id,
            'username': user.username,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'phone_number': user.phone_number,
            'user_type': user.user_type
        }, status=status.HTTP_200_OK)


# sign in with token
class SignInWithTokenView(generics.GenericAPIView):
    serializer_class = SignInWithTokenSerializer
    # TODO: setup short lived tokens for sign in using JWT and refresh tokens using djangorestframework-simplejwt
    def post(self, request, *args, **kwargs):
        # get the token from the header or request data
        token = request.headers.get('Authorization')
        if token and token.startswith('Token '):
            token = token.split(' ')[1]
        elif 'token' in request.data:
            token = request.data.get('token')
        
        # If token is not provided in headers or data, return an error
        if not token or token == 'null':
            # token = request.data.get('token')
            return Response({'detail': 'Token is required'}, status=status.HTTP_400_BAD_REQUEST)
        print(f"Token: {token}")
        try:
            user = Token.objects.get(key=token).user
        except Token.DoesNotExist:
            return Response({'detail': 'Invalid token'}, status=status.HTTP_401_UNAUTHORIZED)

        # Log the user in
        login(request, user, backend='users.backends.PhoneNumberOrEmailBackend')

        return Response({
            'message': 'Sign in successful',
            'user_id': user.id,
            'username': user.username,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'phone_number': user.phone_number,
            'user_type': user.user_type
        }, status=status.HTTP_200_OK)


class SignOutView(generics.GenericAPIView):
    def post(self, request, *args, **kwargs):
        user = request.user
        if user.is_authenticated:
            # Delete the token to log out the user
            Token.objects.filter(user=user).delete()
            return Response({'message': 'Successfully logged out'}, status=status.HTTP_200_OK)
        return Response({'detail': 'User not authenticated'}, status=status.HTTP_401_UNAUTHORIZED)

class CustomerSignUpView(generics.GenericAPIView):
    serializer_class = CustomerSignUpSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        phone_number = serializer.validated_data.get('phone_number')
        password = serializer.validated_data.get('password')
        user_type = serializer.validated_data.get('user_type')
        first_name = serializer.validated_data.get('first_name', '')
        last_name = serializer.validated_data.get('last_name', '')

        # Create the user
        user = User.objects.create_user(
            username=f"{first_name}_{last_name}".lower(),
            password=password,
            phone_number=phone_number,
            user_type=user_type,
            first_name=first_name,
            last_name=last_name
        )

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



# TODO: Driver sign up view

# TODO: Restaurant sign up view