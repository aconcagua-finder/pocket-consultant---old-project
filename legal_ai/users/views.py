import logging
import datetime
import pytz
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import UserRegistrationForm, UserLoginForm
from .models import User, BonusHistory
from legal_ai.payments.models import Tariff
from legal_ai.settings import TIME_ZONE


def register(request):
    referrer_uuid = request.GET.get('ref')  # Извлекаем UUID реферера из URL
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)  # Не сохраняем пользователя сразу
            referrer_uuid = form.cleaned_data.get('referrer_uuid')  # Получаем UUID реферера из формы

            logging.debug(f"User registration with referrer_uuid: {referrer_uuid}")
            tariff = Tariff.objects.filter(name='Freemium').first()  # Находим бесплатный тариф
            if referrer_uuid:
                try:
                    referrer = User.objects.get(uuid=referrer_uuid)  # Находим реферера
                    user.referrer = referrer  # Привязываем реферера к пользователю
                    user.referrer_query_quantity += 5
                    user.tariff = tariff
                    now = datetime.datetime.now(tz=pytz.timezone(TIME_ZONE))
                    user.tariff_change_date = now
                    user.tariff_start_date = now
                    user.save()  # Сохраняем пользователя
                    # Создаём запись в истории начислений
                    user_bonus = BonusHistory.objects.create(
                        user=user,
                        bonus_type='referral_bonus',
                        amount=5
                    )
                    user_bonus.save()
                    referrer.referrer_query_quantity += 10
                    referrer.save()
                    referrer_bonus = BonusHistory.objects.create(
                        user=referrer,
                        bonus_type='referrer_bonus',
                        amount=10
                    )
                    referrer_bonus.save()
                except User.DoesNotExist:
                    pass  # Если реферер не найден, оставляем поле пустым
            login(request, user)
            return redirect('chat:chat')
    else:
        # Передаём UUID реферера в форму через начальные данные
        initial_data = {'referrer_uuid': referrer_uuid} if referrer_uuid else {}
        form = UserRegistrationForm(initial=initial_data)
    return render(request, 'users/register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        form = UserLoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('email')
            password = form.cleaned_data.get('password')
            user = User.objects.filter(email=email).first()
            if user and user.check_password(password):
                login(request, user)
                return redirect('chat:chat')
            else:
                messages.error(request, 'Неверный email или пароль')
    else:
        form = UserLoginForm()
    return render(request, 'users/login.html', {'form': form})

@login_required
def logout_view(request):
    logout(request)
    return redirect('users:login')

@login_required
def apply_promo(request):
    if request.method == 'POST':
        promo_code = request.POST.get('promo_code')
        if promo_code:
            request.user.promo_code = promo_code
            request.user.save()
            messages.success(request, 'Промокод успешно применен')
        else:
            messages.error(request, 'Пожалуйста, введите промокод')
    return redirect('core:home') 