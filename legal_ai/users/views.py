import logging
import json
import datetime
import pytz

from django.views import View
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.http import HttpResponseRedirect
from django.conf import settings
from rest_framework_simplejwt.tokens import RefreshToken

from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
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
            referrer_uuid = form.cleaned_data.get('referrer_uuid')  # Получаем UUID реферера из формы
            privacy_policy_accepted = form.cleaned_data.get('privacy_policy_accepted')
            public_offer_accepted = form.cleaned_data.get('public_offer_accepted')
            promo_code = form.cleaned_data.get('promo_code')  # Получаем промокод из формы
            logging.debug(f"User registration with referrer_uuid: {referrer_uuid}")
            
            now = datetime.datetime.now(tz=pytz.timezone(TIME_ZONE))
            user.tariff_change_date = now
            user.tariff_start_date = now
            
            # Обработка промокода
            PREMIUM_PROMO_CODES = {'CFU', 'CFUNALOG', 'CFUGROUP', 'CFUPROMO'}
            promo_tariff = Tariff.objects.filter(name='Promo').first()
            default_tariff = Tariff.objects.filter(name='Freemium').first()
            
            if promo_code and promo_code in PREMIUM_PROMO_CODES:
                # Проверяем, не активировал ли пользователь уже промокод
                if user.promo_code in PREMIUM_PROMO_CODES:
                    raise ValueError("Вы уже активировали промокод для премиум-подписки")
                
                # Активируем промокод
                user.tariff = promo_tariff
                user.tariff_expiration_date = now + datetime.timedelta(days=365)
                user.base_query_quantity = promo_tariff.query_limit
                user.promo_code = promo_code
                LOGGER.info(f"Промокод {promo_code} применен при регистрации для {user.email}")
            else:
                tariff = default_tariff
            if referrer_uuid:
                try:
                    referrer = User.objects.get(uuid=referrer_uuid)  # Находим реферера
                    user.referrer = referrer  # Привязываем реферера к пользователю
                    user.referrer_query_quantity += 5
                    user.tariff = tariff
                    now = datetime.datetime.now(tz=pytz.timezone(TIME_ZONE))
                    user.tariff_change_date = now
                    user.tariff_start_date = now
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
            if not promo_code or promo_code not in PREMIUM_PROMO_CODES:
                user.tariff = tariff
                user.base_query_quantity = tariff.query_limit
            user.save()
            
            login(request, user)
            
            # Генерация JWT токенов
            refresh = RefreshToken.for_user(user)
            access_token = str(refresh.access_token)
            
            # Создаем редирект с установкой токенов в куки
            response = HttpResponseRedirect('/chat/')
            
            # Устанавливаем токены в куки
            response.set_cookie(
                'access_token',
                access_token,
                httponly=True,
                secure=not settings.DEBUG,
                samesite='Lax',
                max_age=3600  # 1 час
            )
            response.set_cookie(
                'refresh_token',
                str(refresh),
                httponly=True,
                secure=not settings.DEBUG,
                samesite='Lax',
                max_age=7 * 24 * 3600  # 7 дней
            )
            
            return response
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
                
                # Генерация JWT токенов
                refresh = RefreshToken.for_user(user)
                access_token = str(refresh.access_token)
                
                # Создаем редирект с установкой токенов в куки
                response = HttpResponseRedirect('/chat/')
                
                # Устанавливаем токены в куки
                response.set_cookie(
                    'access_token',
                    access_token,
                    httponly=True,
                    secure=not settings.DEBUG,
                    samesite='Lax',
                    max_age=3600  # 1 час
                )
                response.set_cookie(
                    'refresh_token',
                    str(refresh),
                    httponly=True,
                    secure=not settings.DEBUG,
                    samesite='Lax',
                    max_age=7 * 24 * 3600  # 7 дней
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

    # Список действующих промокодов
    PREMIUM_PROMO_CODES = {'CFU', 'CFUNALOG', 'CFUGROUP', 'CFUPROMO'}
    
    # Проверяем валидность промокода
    if promo_code not in PREMIUM_PROMO_CODES:
        LOGGER.warning(f"Недействительный промокод: {promo_code}")
        return JsonResponse({'status': 'error', 'message': 'Недействительный промокод'}, status=400)
    
    # Проверяем, не использовал ли пользователь уже один из промокодов
    if user.promo_code in PREMIUM_PROMO_CODES:
        LOGGER.warning(f"Пользователь {user.email} уже активировал промокод")
        return JsonResponse({'status': 'error', 'message': 'Вы уже активировали промокод для премиум-подписки'}, status=400)
    
    try:
        # Применяем промокод - даем тариф Promo на 365 дней (год)
        TariffService.set_tariff(user, 'Promo', 365)
        
        # Сохраняем промокод ПОСЛЕ успешного применения тарифа
        user.promo_code = promo_code
        user.save()
        
        LOGGER.info(f"Промокод {promo_code} успешно применен для пользователя {user.email}")
        
    except Exception as e:
        LOGGER.error(f"Ошибка при применении промокода {promo_code}: {e}")
        return JsonResponse({'status': 'error', 'message': 'Ошибка при применении промокода'}, status=500)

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

