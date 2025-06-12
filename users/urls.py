from django.urls import path
from .views import(
    SignInView,
    SignInWithTokenView,
    CustomerSignUpView,
    SignOutView,
)
urlpatterns = [
    path('sign_in/', SignInView.as_view(), name='login'),
    path('sign_out/', SignOutView.as_view(), name='logout'),
    path('token_auth/', SignInWithTokenView.as_view(), name='sign_in_with_token'),
    path('customer/sign_up/', CustomerSignUpView.as_view(), name='sign_up'),
]