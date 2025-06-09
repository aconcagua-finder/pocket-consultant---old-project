from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User

class UserRegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    referrer_uuid = forms.CharField(widget=forms.HiddenInput(), required=False)  # Скрытое поле для UUID реферера

    class Meta:
        model = User
        fields = ('email', 'username', 'password1', 'password2', 'referrer_uuid')

class UserLoginForm(forms.Form):
    email = forms.EmailField(required=True)
    password = forms.CharField(widget=forms.PasswordInput, required=True) 