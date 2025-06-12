# apps/users/forms.py
from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from .models import CustomUser

class CustomUserCreationForm(UserCreationForm):
    """
    A form for creating new users in the admin.
    It extends Django's default UserCreationForm and adds
    your custom fields.
    """
    # These fields are required for the admin user creation interface
    # Make sure they align with what your CustomUserManager's create_user expects.
    user_type = forms.ChoiceField(choices=CustomUser.USER_TYPE_CHOICES)
    phone_number = forms.CharField(max_length=15, required=False) # Optional for some types
    fcm_token = forms.CharField(max_length=255, required=False)

    class Meta:
        model = CustomUser
        # Fields that will be displayed in the 'Add User' form.
        # 'email' is the USERNAME_FIELD, 'password' is handled by the base form.
        # 'username' is intentionally omitted here as it's optional in your model.
        fields = ('user_type', 'phone_number', 'fcm_token', 'first_name', 'last_name', 'password') # Add other fields as needed

    # def clean_username(self):
    #     # Since username is optional, you might want to return None if it's empty
    #     # or generate a default one if needed. For now, let it be None.
    #     return self.cleaned_data.get('username')


class CustomUserChangeForm(UserChangeForm):
    """
    A form for updating existing users in the admin.
    """
    # user_type and phone_number might need to be explicitly defined here
    # if you want them to show up correctly and be editable for existing users.
    user_type = forms.ChoiceField(choices=CustomUser.USER_TYPE_CHOICES)
    phone_number = forms.CharField(max_length=15, required=False)
    fcm_token = forms.CharField(max_length=255, required=False)


    class Meta:
        model = CustomUser
        # Fields that will be displayed in the 'Change User' form.
        # Include all fields you want to be manageable via this form.
        fields = ('username','email', 'user_type', 'phone_number', 'fcm_token', 'first_name', 'last_name',
                  'is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')

    # def clean_username(self):
    #     # Same as above, handle optional username for existing users
    #     return self.cleaned_data.get('username')