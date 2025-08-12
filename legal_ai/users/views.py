import logging
import json
import datetime
from email.policy import default

import pytz

from django.views import View
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib import messages
from rest_framework_simplejwt.tokens import RefreshToken
from django.http import HttpResponseRedirect
from django.conf import settings
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from .forms import UserRegistrationForm, UserLoginForm
from .models import User, BonusHistory, Feedback
from legal_ai.payments.models import Tariff
from legal_ai.payments.services.tariff_service import TariffService
from legal_ai.settings import TIME_ZONE, LOGGER


def register(request):
    referrer_uuid = request.GET.get('ref')  # Извлекаем UUID реферера из URL
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)  # Не сохраняем пользователя сразу
            promo_code = form.cleaned_data.get('promo_code')
            referrer_uuid = form.cleaned_data.get('referrer_uuid')  # Получаем UUID реферера из формы
            privacy_policy_accepted = form.cleaned_data.get('privacy_policy_accepted')
            public_offer_accepted = form.cleaned_data.get('public_offer_accepted')
            logging.debug(f"User registration with referrer_uuid: {referrer_uuid}")

            now = datetime.datetime.now(tz=pytz.timezone(TIME_ZONE))
            user.tariff_change_date = now
            user.tariff_start_date = now

            PREMIUM_PROMO_CODES = {'CFU', 'CFUNALOG', 'CFUGROUP', 'CFUPROMO'}  # множество промокодов для премиума
            promo_tariff = Tariff.objects.filter(name='Promo').first()
            default_tariff = Tariff.objects.filter(name='Freemium').first()

            if promo_code:
                if promo_code in PREMIUM_PROMO_CODES:
                    # Проверяем, не активировал ли пользователь уже какой-то промокод из этой группы
                    if user.promo_code in PREMIUM_PROMO_CODES:
                        # Пользователь уже активировал промокод из этой группы
                        raise ValueError("Вы уже активировали промокод для премиум-подписки")

                    # Активируем промокод
                    user.tariff = promo_tariff
                    user.tariff_expiration_date = now + datetime.timedelta(days=365)
                    user.base_query_quantity = promo_tariff.query_limit
                    user.promo_code = promo_code  # сохраняем конкретный промокод
                    user.save()
                else:
                    # Обработка других промокодов (если есть)
                    pass
            else:
                tariff = default_tariff

            if referrer_uuid:
                try:
                    referrer = User.objects.get(uuid=referrer_uuid)  # Находим реферера
                    user.referrer = referrer  # Привязываем реферера к пользователю
                    user.referrer_query_quantity += 5
                    user.tariff = tariff
                    user.base_query_quantity = tariff.query_limit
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
            user.public_offer_accepted = public_offer_accepted
            user.privacy_policy_accepted = privacy_policy_accepted
            user.tariff = tariff
            user.base_query_quantity = tariff.query_limit
            user.save()
            login(request, user)

            #return redirect('chat:chat_view')
            # 2. Генерация JWT токена
            refresh = RefreshToken.for_user(user)
            access_token = str(refresh.access_token)

            # 3. Перенаправление на страницу редиректа с токеном
            redirect_url = f"/chat"  # тут будет урл страницы с чатом
            response = HttpResponseRedirect(redirect_url)

            # 4. Дополнительно устанавливаем cookie (опционально)
            response.set_cookie(
                'access_token',
                access_token,
                httponly=True,
                secure=not settings.DEBUG,
                samesite='Lax',
                max_age=3600
            )
            response.set_cookie(
                'refresh_token',
                str(refresh),
                httponly=True,
                secure=not settings.DEBUG,
                samesite='Lax',
                max_age=7 * 24 * 3600  # например, 7 дней
            )

            return response

    else:
        # Передаём UUID реферера в форму через начальные данные
        initial_data = {'referrer_uuid': referrer_uuid} if referrer_uuid else {}
        form = UserRegistrationForm(initial=initial_data)
    return render(request, 'users/register.html', {'form': form})


# def login_view(request):
#     if request.method == 'POST':
#         form = UserLoginForm(request.POST)
#         if form.is_valid():
#             email = form.cleaned_data.get('email')
#             password = form.cleaned_data.get('password')
#             user = User.objects.filter(email=email).first()
#             if user and user.check_password(password):
#                 login(request, user)
#                 return redirect('chat:chat_view')
#             else:
#                 messages.error(request, 'Неверный email или пароль')
#     else:
#         form = UserLoginForm()
#     return render(request, 'users/login.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        form = UserLoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('email')
            password = form.cleaned_data.get('password')
            user = User.objects.filter(email=email).first()

            if user and user.check_password(password):
                # 1. Стандартный Django login
                login(request, user)

                # 2. Генерация JWT токена
                refresh = RefreshToken.for_user(user)
                access_token = str(refresh.access_token)

                # 3. Перенаправление на страницу редиректа с токеном
                redirect_url = f"/chat" # тут будет урл страницы с чатом
                response = HttpResponseRedirect(redirect_url)

                # 4. Дополнительно устанавливаем cookie (опционально)
                response.set_cookie(
                    'access_token',
                    access_token,
                    httponly=True,
                    secure=not settings.DEBUG,
                    samesite='Lax',
                    max_age=3600
                )
                response.set_cookie(
                    'refresh_token',
                    str(refresh),
                    httponly=True,
                    secure=not settings.DEBUG,
                    samesite='Lax',
                    max_age=7 * 24 * 3600  # например, 7 дней
                )

                return response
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
@require_POST
def apply_promo(request):
    """
    Применяет промокод к пользователю.
    """
    data = json.loads(request.body)
    promo_code = data.get('promo_code')
    user = request.user

    # Проверяем, передан ли промокод
    if not promo_code:
        LOGGER.warning("Промокод не был предоставлен")
        return JsonResponse({'status': 'error', 'message': 'Пожалуйста, введите промокод'}, status=400)

    try:
        # TODO Замените эту часть на вашу логику проверки промокода/ пока проверка только на фронте
        # valid_promo = PromoCode.objects.get(code=promo_code, is_active=True)
        # Проверяем, существует ли промокод (добавьте свою логику проверки)
        # Например, предположим, что у вас есть модель PromoCode
        PREMIUM_PROMO_CODES = {'CFU', 'CFUNALOG', 'CFUGROUP', 'CFUPROMO'}  # множество промокодов для премиума

        if promo_code:
            if promo_code in PREMIUM_PROMO_CODES:
                # Проверяем, не активировал ли пользователь уже какой-то промокод из этой группы
                if user.promo_code in PREMIUM_PROMO_CODES:
                    # Пользователь уже активировал промокод из этой группы
                    raise ValueError("Вы уже активировали промокод для премиум-подписки")

                # Активируем промокод

                TariffService.set_tariff(user, 'Promo', 365)
                user.promo_code = promo_code
                user.save()
    except Exception as e:
        LOGGER.warning(f"Недействительный промокод: {promo_code} \n {e}")
        return JsonResponse({'status': 'error', 'message': 'Недействительный промокод'}, status=400)

    # Применяем промокод к пользователю
    user.promo_code = promo_code
    user.save()
    LOGGER.info(f"Промокод {promo_code} успешно применен для пользователя {request.user.email}")

    # Возвращаем успешный ответ
    return JsonResponse({'status': 'success', 'message': f'Промокод {promo_code} успешно применен'})


@login_required
@require_POST
def manage_auto_subscription(request):
    """
    Управляет автоматической подпиской пользователя.
    """
    data = json.loads(request.body)
    action = data.get('action')
    user = request.user

    if action == 'enable_auto_subscription':
        if not user.save_payment_method:
            user.save_payment_method = True
            user.save()  # Не забудьте сохранить изменения в базе данных!
            return JsonResponse({'status': 'success', 'message': 'Автоматическая оплата успешно включена'})
        else:
            return JsonResponse({'status': 'error', 'message': 'Автоматическая оплата уже включена'})
    elif action == 'disable_auto_subscription':
        if user.save_payment_method:
            user.save_payment_method = False
            user.save()  # Сохраняем изменения
            return JsonResponse({'status': 'success', 'message': 'Автоматическая оплата успешно отключена'})
        else:
            return JsonResponse({'status': 'error', 'message': 'Автоматическая оплата уже отключена'})
    else:
        return JsonResponse({'status': 'error', 'message': 'Неверное действие'})


@method_decorator(login_required, name='dispatch')
@method_decorator(require_http_methods(["POST"]), name='dispatch')
class SubmitFeedbackView(View):

    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
            email = data.get('email')
            feedback = data.get('feedback')
        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Неверный формат данных'}, status=400)

        if not email or not feedback:
            return JsonResponse({'status': 'error', 'message': 'Пожалуйста, заполните все поля'}, status=400)

        # Сохранение отзыва
        Feedback.objects.create(user=request.user, feedback_text=feedback)

        return JsonResponse({'status': 'success', 'message': 'Отзыв успешно отправлен'})

