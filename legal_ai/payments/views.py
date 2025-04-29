import uuid

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import render
from django.views import View
from legal_ai.payments.models import Payment, Tariff
from legal_ai.payments.services.yookassa_service import YookassaService
from legal_ai.payments.serializers import TariffAddedSerializer
from legal_ai.settings import LOGGER, BASE_URL


class TariffAdded(APIView):

    def post(self, request):
        ser = TariffAddedSerializer(data=request.data)
        if not ser.is_valid():
            return Response(data='not ok', status=status.HTTP_400_BAD_REQUEST)

        # Получаем данные из запроса
        user = request.user
        data = ser.validated_data
        tariff_name = data.get('tariff_name')
        payment_period = data.get('payment_period')
        # Получаем тариф и пользователя
        tariff = Tariff.objects.get(name=tariff_name)
        # Определяем сумму платежа
        amount = tariff.price_per_year if payment_period == 'yearly' else tariff.price_per_month
        yookassa_service = YookassaService()
        idempotence_key = str(uuid.uuid4())
        LOGGER.debug('Создание платежа у нас в базе')
        save_payment_method = user.save_payment_method
        payment_method_id = user.payment_method_id if user.payment_method_id and save_payment_method else None
        payment = Payment(
            internal_id=idempotence_key,
            user=user,
            tariff=tariff,
            yookassa_payment_id='',
            status='pending',
            amount=amount,
            payment_period=payment_period,
        )
        return_url = f'{BASE_URL}/payments/success_payment/?user_id={user.id}&payment_id={payment.internal_id}&payment_period={payment_period}'

        receipt = {
            "customer": {
                "email": user.email,
            },
            "items": [
                {
                    "description": "Подписка на сервис Карманный консультант",  # // Наименование товара или услуги
                    "quantity": "1.00",  # // Количество (всегда строка с двумя знаками после запятой)
                    "amount": {
                        "value": amount,  # // Стоимость единицы товара (всегда строка с двумя знаками после запятой)
                        "currency": "RUB"  # // Валюта (например, RUB, USD, EUR)
                    },
                    "tax_system_code": "1",
                    "vat_code": "4",
                }
            ]
        }

        # Создаем платеж в YooKassa
        LOGGER.debug('Создание платежа в YooKassa')
        payment_data = yookassa_service.create_payment(
            amount=amount,
            currency='RUB',
            idempotence_key=idempotence_key,
            description=f'Оплата за месячную подписку на сервис Карманный консультант, тариф: {tariff_name}',
            return_url=return_url,
            receipt=receipt,
            user_email=user.email,
            save_payment_method=save_payment_method,
            payment_method_id=payment_method_id,
        )
        # Сохраняем платеж в базе данных
        payment.yookassa_payment_id = payment_data['payment_id']
        payment.status = payment_data['status']
        payment.save()
        LOGGER.debug('Платеж сохранен в базе данных')
        # Перенаправляем пользователя на страницу подтверждения оплаты
        return Response({'confirmation_url': payment_data['confirmation_url']}, status=status.HTTP_200_OK)


class SuccessPaymentPageView(View):

    def get(self, request):

        internal_payment_id = request.GET.get("payment_id")
        # TODO вынести в сервисный слой
        payment = Payment.objects.get(internal_id=internal_payment_id)
        yookassa_service = YookassaService()
        payment_data = yookassa_service.get_payment_status(payment_id=payment.yookassa_payment_id)

        if payment_data['id'] == payment.yookassa_payment_id and payment_data['status'] != payment.status:
            payment.status = payment_data['status']
            payment.save()

        if payment_data['status'] == 'succeeded':
            if payment_data.get("payment_method_saved"):
                user = payment.user
                user.payment_method = payment_data["payment_method_id"]
                user.save_payment_method = True
                user.save()

            return render(request, 'payment_completed.html')
        else:
            return render(request, 'payment_error.html')
