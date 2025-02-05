from django.contrib.auth import authenticate
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
# from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model

User = get_user_model()

class SignInView(APIView):
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        fcm_token = request.data.get('fcm_token')
        print(username, password)
        # possibly have to set up a custom user backend
        user = authenticate(username=username, password=password)
        
        if user is not None:
            if request.data.get('has_token') == 'true':
                token = Token.objects.get(user=user)
            else:
                token = Token.objects.create(user=user)
            print(token.key)
            user = User.objects.get(id=user.id)
            user.fcm_token = fcm_token
            user.save()
            # Assuming you want to return some basic user info
            return Response({
                'message': 'Login successful',
                'user': {
                    'auth_token': token.key,
                    'id': user.id,
                    'username': user.username,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'email': user.email,
                    'phone_number': user.phone,
                    # Add any other user info you want to return
                }
            })
        else:
            return Response({'message': 'Your username or password is incorrect'}, status=status.HTTP_401_UNAUTHORIZED)

# token authentication for login persistence
class AuthTokenView(APIView):
    # only allows users who have logged in before
    permission_classes = [IsAuthenticated]
    def post(self, request):
        
        print(request.user)
        fcm_token = request.data.get('fcm_token')
        print(fcm_token)
        user = User.objects.get(id=request.user.id)
        user.fcm_token = fcm_token
        user.save()
        # Assuming you want to refresh the token
        try:
            token = Token.objects.get(key=request.headers['Authorization'].split(' ')[1])
            return Response({
                'message': 'Token refreshed',
                'user': {
                    'auth_token': token.key,
                    'id': request.user.id,
                    'username': request.user.username,
                    'first_name': request.user.first_name,
                    'last_name': request.user.last_name,
                    'email': request.user.email,
                    'phone_number': request.user.phone,
                    # Add any other user info you want to return
                }
            }, status=status.HTTP_200_OK)
        except Token.DoesNotExist:
            return Response({'error': 'Invalid token'}, status=status.HTTP_401_UNAUTHORIZED)


# Do i even need this? sign in data on the frontend will be cleared   
class SignOutView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        token = Token.objects.get(user=request.user)
        token.delete()
        # get user from db
        user = User.objects.get(id=request.user.id)
        # remove fcm token
        user.fcm_token = ''
        
        # Assuming you want to logout the user
        # request.user.auth_token.delete()
        return Response({'message': 'Logout successful'}, status=status.HTTP_200_OK)
    
# implement a sign up view
class SignUpView(APIView):
    def post(self, request):
        # get the user data
        data = request.data
        print(data)
        # create the user
        user = User.objects.create_user(
            username=data['username'],
            email=data['email'],
            password=data['password'],
            first_name=data['first_name'],
            last_name=data['last_name'],
            phone=data['phone_number'],
            fcm_token=data['fcm_token']
        )
        return Response({'message': 'User created'}, status=status.HTTP_201_CREATED)

class Profile(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        print(request.headers['Authorization'])
        user = request.user
        return Response({
            'user': {
                'id': user.id,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
                'phone_number': user.phone,
                # Add any other user info you want to return
            }
        }, status=status.HTTP_200_OK)
    
    # update user profile
    def post(self, request):
        user = request.user
        data = request.data
        user.first_name = data['first_name']
        user.last_name = data['last_name']
        user.email = data['email']
        user.phone = data['phone_number']
        user.save()
        return Response({
            'user': {
                'id': user.id,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
                'phone_number': user.phone, 
                # Add any other user info you want to return
            }
        }, status=status.HTTP_200_OK)