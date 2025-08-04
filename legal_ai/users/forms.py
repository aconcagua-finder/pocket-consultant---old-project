from django import forms
from django.utils.safestring import mark_safe
from django.contrib.auth.forms import UserCreationForm
from .models import User


class UserRegistrationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        label="Адрес электронной почты"
    )

    phone = forms.CharField(
        required=False,
        max_length=15,
        label="Телефон"
    )

    promo_code = forms.CharField(required=False, max_length=10, label="Промо-код")

    privacy_policy_accepted = forms.BooleanField(
        required=True,
        label=mark_safe(
            'Я ознакомился(ась) и согласен(на) с <a href="/privacy/">политикой конфиденциальности</a>')
    )

    public_offer_accepted = forms.BooleanField(
        required=True,
        label=mark_safe('Я принимаю условия <a href="/offer/">публичной оферты</a>')
    )

    referrer_uuid = forms.CharField(
        widget=forms.HiddenInput(),
        required=False,
        label=""
    )

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2", "privacy_policy_accepted", "public_offer_accepted",
                  "referrer_uuid") # Скрытое поле для UUID реферера

    class Meta:
        model = User
        fields = ('email', 'username', 'password1', 'password2', 'referrer_uuid')

class UserLoginForm(forms.Form):
    email = forms.EmailField(required=True)
    password = forms.CharField(widget=forms.PasswordInput, required=True) 