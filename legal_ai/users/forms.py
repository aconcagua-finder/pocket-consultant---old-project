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
        required=True,
        label="Номер телефона",
        max_length=20,
        widget=forms.TextInput(attrs={'placeholder': '+7 (___) ___-__-__'})
    )

    # phone = forms.CharField(
    #     required=True,
    #     max_length=15,
    #     label="Телефон"
    # )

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
    
    promo_code = forms.CharField(
        required=False,
        label="Промокод (если есть)",
        max_length=50,
        widget=forms.TextInput(attrs={'placeholder': 'Введите промокод'})
    )

    class Meta:
        model = User
        fields = ("username", "email", "phone", "password1", "password2", "privacy_policy_accepted", "public_offer_accepted",
                  "referrer_uuid", "promo_code") # Скрытое поле для UUID реферера и промокод

class UserLoginForm(forms.Form):
    email = forms.EmailField(required=True)
    password = forms.CharField(widget=forms.PasswordInput, required=True) 