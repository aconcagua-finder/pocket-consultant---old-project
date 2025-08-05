import json
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from legal_ai.api.schemas.payment import (
    PromoCodeSchema,
    PaymentCheckoutSchema,
    SubscriptionInfoSchema
)
from legal_ai.payments.models import Tariff, Payment
from legal_ai.users.models import User
from legal_ai.settings import LOGGER
from legal_ai.payments.services.tariff_service import TariffService
from drf_spectacular.utils import (
    extend_schema,
    OpenApiExample,
    OpenApiResponse,
    extend_schema_view
)


@extend_schema_view(
    post=extend_schema(
        summary="Применить промокод",
        description="""
        Применяет промокод к аккаунту пользователя.
        В случае успеха возвращает обновленные данные пользователя.
        """,
        request=PromoCodeSchema,
        responses={
            200: OpenApiResponse(
                response=dict,
                description="Промокод успешно применен",
                examples=[
                    OpenApiExample(
                        "Успешное применение промокода",
                        value={
                            "data": {
                                "message": "Промокод успешно применен",
                                "user_data": {
                                    "tariff_name": "Premium",
                                    "tariff_query_limit": 1000,
                                    "tariff_start_date": "2023-01-01",
                                    "tariff_expiration_date": "2024-01-01",
                                    "referrer_query_quantity": 50,
                                    "base_query_quantity": 500,
                                    "auto_subscription": True,
                                    "promo_code": "SUMMER2023",
                                    "referral_link": "https://example.com/ref/abc123",
                                    "user_email": "user@example.com"
                                }
                            },
                            "error": None
                        }
                    )
                ]
            ),
            400: OpenApiResponse(
                response=dict,
                description="Неверный промокод",
                examples=[
                    OpenApiExample(
                        "Неверный промокод",
                        value={
                            "data": None,
                            "error": "Промокод недействителен или уже использован"
                        }
                    )
                ]
            ),
            500: OpenApiResponse(
                response=dict,
                description="Ошибка сервера",
                examples=[
                    OpenApiExample(
                        "Ошибка сервера",
                        value={
                            "data": None,
                            "error": "Не удалось применить промокод"
                        }
                    )
                ]
            )
        },
        examples=[
            OpenApiExample(
                "Пример запроса",
                value={
                    "promo_code": "SUMMER2023"
                },
                request_only=True
            )
        ],
        tags=["Промокоды"]
    )
)
class PromoCodeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            data = PromoCodeSchema(**request.data)
            user = request.user

            self._apply_promo_code(user, data.promo_code)
            new_user_data = User.objects.get(pk=user.pk)

            tariff_query_limit = new_user_data.tariff.query_limit
            tariff_start_date = new_user_data.tariff_start_date
            tariff_expiration_date = new_user_data.tariff_expiration_date
            referrer_query_quantity = new_user_data.referrer_query_quantity
            auto_subscription = new_user_data.save_payment_method
            promo_code = new_user_data.promo_code
            referral_link = new_user_data.referral_link

            user_data = {
                'tariff_name': new_user_data.tariff.name,
                'tariff_query_limit': tariff_query_limit,
                'tariff_start_date': tariff_start_date,
                'tariff_expiration_date': tariff_expiration_date,
                'referrer_query_quantity': referrer_query_quantity,
                'base_query_quantity': new_user_data.base_query_quantity,
                'auto_subscription': auto_subscription,
                'promo_code': promo_code,
                'referral_link': referral_link,
                'user_email': new_user_data.email
            }

            return Response({
                'data': {
                    'message': 'Промокод успешно применен',
                    'user_data': user_data,
                },
                'error': None
            })

        except ValidationError as e:
            return Response({
                'data': None,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            LOGGER.error(f"Promo code error: {str(e)}")
            return Response({
                'data': None,
                'error': 'Failed to apply promo code'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _apply_promo_code(self, user, promo_code):

        try:
            # Проверяем, существует ли промокод (добавьте свою логику проверки)
            PREMIUM_PROMO_CODES = {'CFU', 'CFUNALOG', 'CFUGROUP', 'CFUPROMO'}  # множество промокодов для премиума

            if promo_code in PREMIUM_PROMO_CODES:
                # Проверяем, не активировал ли пользователь уже какой-то промокод из этой группы
                if user.promo_code in PREMIUM_PROMO_CODES:
                    # Пользователь уже активировал промокод из этой группы
                    return Response({
                        'data': None,
                        'error': 'Вы уже активировали промокод для премиум-подписки'
                    }, status=status.HTTP_400_BAD_REQUEST)

                # Активируем промокод
                TariffService.set_tariff(user, 'Promo', 365)
                user.promo_code = promo_code
                user.save()
                LOGGER.info(f"Промокод {promo_code} успешно применен для пользователя {user.email}")
        except Exception as e:
            LOGGER.warning(f"Недействительный промокод: {promo_code} \n {e}")
            return Response({
                'data': None,
                'error': 'Недействительный промокод'
            }, status=status.HTTP_400_BAD_REQUEST)


class PaymentCheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            data = PaymentCheckoutSchema(**request.data)
            user = request.user
            tariff = get_object_or_404(Tariff, name=data.tariff_id)

            # Создаем платеж в базе
            payment = self._create_payment(user, tariff, data)

            # Возвращаем URL для редиректа на платежную систему
            return Response({
                'data': {
                    'payment_id': payment.id,
                    'payment_url': self._get_payment_gateway_url(payment),
                    'confirmation_token': payment.internal_id
                },
                'error': None
            })

        except ValidationError as e:
            return Response({
                'data': None,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            LOGGER.error(f"Payment error: {str(e)}")
            return Response({
                'data': None,
                'error': 'Payment processing failed'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _create_payment(self, user, tariff, data):
        return Payment.objects.create(
            user=user,
            tariff=tariff,
            amount=self._calculate_amount(tariff, data.period),
            payment_period=data.period,
            save_payment_method=data.save_payment_method
        )

    def _get_payment_gateway_url(self, payment):
        # Интеграция с платежной системой (например, YooKassa)
        return f"https://yookassa.ru/payment?order_id={payment.internal_id}"


class SubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            user = request.user
            data = self._prepare_subscription_data(user)

            return Response({
                'data': SubscriptionInfoSchema(**data).__dict__,
                'error': None
            })

        except Exception as e:
            LOGGER.error(f"Subscription error: {str(e)}")
            return Response({
                'data': None,
                'error': 'Failed to get subscription info'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _prepare_subscription_data(self, user):
        active_payment = Payment.objects.filter(
            user=user,
            status='succeeded'
        ).order_by('-created_at').first()

        return {
            'current_tariff': self._get_tariff_info(user.tariff) if user.tariff else None,
            'active_until': (user.tariff_expiration_date.isoformat()
                             if user.tariff_expiration_date else None),
            'auto_renewal': user.save_payment_method,
            'last_payment': self._get_payment_info(active_payment),
            'available_tariffs': [
                self._get_tariff_info(tariff)
                for tariff in Tariff.objects.filter(is_active=True)
            ]
        }

    def _get_tariff_info(self, tariff):
        if not tariff:
            return None

        return {
            'id': tariff.id,
            'name': tariff.name,
            'description': tariff.description,
            'monthly_price': tariff.price_per_month,
            'yearly_price': tariff.price_per_year,
            'query_limit': tariff.query_limit
        }

    def _get_payment_info(self, payment):
        if not payment:
            return None

        return {
            'amount': payment.amount,
            'date': payment.created_at.isoformat(),
            'period': payment.payment_period
        }
