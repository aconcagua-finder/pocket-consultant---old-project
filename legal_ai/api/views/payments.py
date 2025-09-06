
import uuid
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from legal_ai.api.schemas.payment import (
    SubscriptionInfoSchema
)
from legal_ai.payments.models import Tariff, Payment
from legal_ai.users.models import User
from legal_ai.payments.services.yookassa_service import YookassaService
from legal_ai.settings import LOGGER, BASE_URL
from legal_ai.payments.services.tariff_service import TariffService
from legal_ai.api.serializers.payment import PromoCodeSerializer, PaymentCheckoutSerializer
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import (
    extend_schema_view,
    extend_schema,
    OpenApiResponse,
    OpenApiExample
)


@extend_schema_view(
    post=extend_schema(
        summary="Применить промокод",
        description="Применяет промокод к аккаунту пользователя. В случае успеха возвращает обновленные данные пользователя.",
        request=PromoCodeSerializer,
        responses={
            200: OpenApiResponse(
                response=dict,
                description="Промокод успешно применен",
                examples=[
                    OpenApiExample(
                        "Пример успешного ответа",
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
                value={"promo_code": "CFU"},
                request_only=True
            )
        ],
    )
)
class PromoCodeView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PromoCodeSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        promo_code = serializer.validated_data["promo_code"]

        user = request.user

        try:
            self._apply_promo_code(user, promo_code)
        except ValidationError as e:
            return Response({"data": None, "error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            LOGGER.error(f"Promo code error: {str(e)}", exc_info=True)
            return Response({"data": None, "error": "Failed to apply promo code"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # Формируем обновленные данные пользователя
        new_user_data = User.objects.get(pk=user.pk)
        user_data = {
            "tariff_name": new_user_data.tariff.name,
            "tariff_query_limit": new_user_data.tariff.query_limit,
            "tariff_start_date": new_user_data.tariff_start_date,
            "tariff_expiration_date": new_user_data.tariff_expiration_date,
            "referrer_query_quantity": new_user_data.referrer_query_quantity,
            "base_query_quantity": new_user_data.base_query_quantity,
            "auto_subscription": new_user_data.save_payment_method,
            "promo_code": new_user_data.promo_code,
            "referral_link": new_user_data.referral_link,
            "user_email": new_user_data.email
        }

        return Response({
            "data": {"message": "Промокод успешно применен", "user_data": user_data},
            "error": None
        })

    def _apply_promo_code(self, user, promo_code):
        PREMIUM_PROMO_CODES = {"CFU", "CFUNALOG", "CFUGROUP", "CFUPROMO"}

        if promo_code not in PREMIUM_PROMO_CODES:
            raise ValidationError("Недействительный промокод")

        if user.promo_code in PREMIUM_PROMO_CODES:
            raise ValidationError("Вы уже активировали промокод для премиум-подписки")

        TariffService.set_tariff(user, "Promo", 30)  # Промокод на месяц
        user.promo_code = promo_code
        user.save()
        LOGGER.info(f"Промокод {promo_code} успешно применен для пользователя {user.email}")


@extend_schema_view(
    post=extend_schema(
        summary="Создать платеж",
        description="Создает платеж для выбранного тарифа и возвращает URL для редиректа на платежную систему.",
        request=PaymentCheckoutSerializer,
        responses={
            200: OpenApiResponse(
                description="Платеж успешно создан",
                examples=[
                    OpenApiExample(
                        "Пример успешного ответа",
                        value={
                            "data": {
                                "payment_id": 123,
                                "payment_url": "https://yookassa.ru/payment?order_id=abcd1234",
                                "confirmation_token": "abcd1234"
                            },
                            "error": None
                        }
                    )
                ]
            ),
            400: OpenApiResponse(
                description="Ошибка валидации данных",
                examples=[
                    OpenApiExample(
                        "Пример ошибки 400",
                        value={
                            "data": None,
                            "error": "Invalid tariff_name"
                        }
                    )
                ]
            ),
            500: OpenApiResponse(
                description="Ошибка сервера",
                examples=[
                    OpenApiExample(
                        "Пример ошибки 500",
                        value={
                            "data": None,
                            "error": "Payment processing failed"
                        }
                    )
                ]
            )
        },
        examples=[
            OpenApiExample(
                "Пример запроса",
                value={
                    "tariff_name": "Premium",
                    "period": "monthly",
                    "save_payment_method": True
                },
                request_only=True
            )
        ],
    )
)
class PaymentCheckoutView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PaymentCheckoutSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user

        try:
            # Получаем тариф
            tariff = get_object_or_404(Tariff, name=data['tariff_name'])

            # Сумма платежа
            amount = tariff.price_per_year if data['period'] == 'yearly' else tariff.price_per_month

            # Создаем платеж в базе
            idempotence_key = str(uuid.uuid4())
            save_payment_method = data.get('save_payment_method', False)
            payment_method_id = user.payment_method if user.payment_method and save_payment_method else None

            payment = Payment.objects.create(
                internal_id=idempotence_key,
                user=user,
                tariff=tariff,
                status='pending',
                amount=amount,
                payment_period=data['period'],
                save_payment_method=save_payment_method
            )

            # Формируем receipt для YooKassa
            receipt = {
                "customer": {"email": user.email},
                "items": [{
                    "description": f"Подписка на сервис Карманный консультант, тариф: {tariff.name}",
                    "quantity": "1.00",
                    "amount": {"value": amount, "currency": "RUB"},
                    "tax_system_code": "3",
                    "vat_code": "1",
                    "payment_subject": "service",
                    "payment_mode": "full_payment",
                }]
            }

            # Создаем платеж в YooKassa
            yookassa_service = YookassaService()
            return_url = f'{BASE_URL}/payments/success_payment/?user_id={user.id}&payment_id={payment.internal_id}&payment_period={data["period"]}'
            payment_data = yookassa_service.create_payment(
                amount=amount,
                currency='RUB',
                idempotence_key=idempotence_key,
                description=f'Оплата за подписку, тариф: {tariff.name}',
                return_url=return_url,
                receipt=receipt,
                user_email=user.email,
                save_payment_method=save_payment_method,
                payment_method_id=payment_method_id,
            )

            # Сохраняем данные YooKassa
            payment.yookassa_payment_id = payment_data['payment_id']
            payment.status = payment_data['status']
            payment.save()

            return Response({
                'data': {
                    'payment_id': payment.id,
                    'payment_url': payment_data['confirmation_url'],
                    'confirmation_token': payment.internal_id
                },
                'error': None
            })

        except ValidationError as e:
            return Response({'data': None, 'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            LOGGER.error(f"Payment processing failed: {str(e)}", exc_info=True)
            return Response({'data': None, 'error': 'Payment processing failed'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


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
