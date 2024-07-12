from django.urls import path
from .views import SignInView, AuthTokenView, SignOutView, SignUpView, Profile

urlpatterns = [
    path('api/signin/', SignInView.as_view(), name='api_signin'),
    path('api/token_auth/', AuthTokenView.as_view(), name='api_refresh_token'),
    path('api/signout/', SignOutView.as_view(), name='api_signout'),
    path('api/signup/', SignUpView.as_view(), name='api_signup'),
    path('api/profile/', Profile.as_view(), name='api_profile'),
]