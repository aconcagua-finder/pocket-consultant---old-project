import uuid
from datetime import timedelta
from django.utils import timezone
from django.db import transaction
from yookassa import Configuration
from yookassa import Payment as YookassaPayment
from legal_ai.payments.models import Payment
from legal_ai.settings import YOOKASSA_SHOP_ID, YOOKASSA_SECRET_KEY, LOGGER


class YookassaService:

    def __init__(self):
        self.shop_id = YOOKASSA_SHOP_ID
        self.secret_key = YOOKASSA_SECRET_KEY
        self.initialized = False

        # Initialize the Yookassa SDK if credentials are available
        if self.shop_id and self.secret_key:
            try:
                Configuration.account_id = self.shop_id
                Configuration.secret_key = self.secret_key
                self.initialized = True
            except Exception as e:
                LOGGER.error(f"Failed to initialize Yookassa configuration: {str(e)}")
                self.initialized = False
        LOGGER.info("Yookassa Service initialized")


    def create_payment(self, amount, description, return_url, currency, idempotence_key, receipt=None, user_email=None,
                       save_payment_method=False, payment_method_id=False, metadata=None):
        """
        Create a payment in Yookassa

        Args:
            amount: Payment amount (in rubles)
            description: Payment description
            return_url: URL to redirect user after payment
            currency: Payment currency
            user_email: User's email (optional)
            idempotence_key: Unique key for preventing duplicate requests
            metadata: Additional payment metadata (optional)
            save_payment_method: Flag to save payment method for future payments
            payment_method_id: Payment method ID

        Returns:
            dict: Payment information or error object
        """
        if not self.initialized:
            return {
                "error": "Yookassa is not properly configured",
                "payment_url": None,
                "payment_id": None
            }

        try:

            payment_data = {
                "amount": {
                    "value": str(amount),
                    "currency": currency
                },
                "description": description,
                "confirmation": {
                    "type": "redirect",
                    "return_url": return_url
                },
                "capture": True,
                'save_payment_method': save_payment_method,
                'idempotence_key': idempotence_key,
                "metadata": metadata or {}
            }

            if save_payment_method and payment_method_id:
                payment_data["payment_method_id"] = payment_method_id


            payment_data["receipt"] = receipt

            LOGGER.debug(f"Payment Data: {payment_data}")
            payment = YookassaPayment.create(payment_data, idempotence_key)
            LOGGER.debug(f"Payment ID: {payment.id}")

            from legal_ai.tasks import check_payment_status
            check_payment_status.apply_async(args=(payment.id,), countdown=60)  # Проверить через 1 минуту

            return {
                "payment_id": payment.id,
                "confirmation_url": payment.confirmation.confirmation_url,
                "status": payment.status,
                "error": None,
                'idempotence_key': idempotence_key
            }

        except Exception as e:
            LOGGER.error(f"Yookassa payment creation failed: {str(e)}")
            return {
                "error": f"Payment creation failed: {str(e)}",
                "payment_url": None,
                "payment_id": None
            }

    def get_payment_status(self, payment_id):
        """
        Получает статус платежа по его ID.

        :param payment_id: ID платежа в YooKassa.
        :return: Словарь с данными о статусе платежа.
        """
        try:
            payment = YookassaPayment.find_one(payment_id)
            LOGGER.debug(f"Payment: {payment}")
            payment_method_saved = None
            payment_method_id = None
            if payment.payment_method:
                payment_method_saved = payment.payment_method.saved
                payment_method_id = payment.payment_method.id

            return {
                "id": payment.id,
                "status": payment.status,
                "paid": payment.paid,
                "amount": payment.amount.value,
                "currency": payment.amount.currency,
                "created_at": payment.created_at,
                "payment_method_saved": payment_method_saved,
                "payment_method_id": payment_method_id
            }
        except Exception as e:
            raise ValueError(f"Ошибка при получении статуса платежа: {str(e)}") from e

    def cleanup_expired_unpaid_payments(self):
        expired_unpaid_payments = Payment.objects.filter(status='pending')
        for payment in expired_unpaid_payments:
            try:
                payment_data = self.get_payment_status(payment.yookassa_payment_id)
                if payment_data['status'] == 'pending':
                    payment.delete()
            except Exception as e:
                LOGGER.debug(f'Ошибка при удалениии платежа {payment.id} статуса платежа: {str(e)}')

    def process_recurring_payment(self, user, tariff, amount):
        with transaction.atomic():
            idempotence_key = uuid.uuid4()
            payment_data = self.create_payment(
                amount=amount,
                currency='RUB',
                idempotence_key=idempotence_key,
                description=f'Оплата за месячную подписку на сервис Карманный консультант, тариф: {tariff.name}',
                return_url=None,
                user_email=user.email,
                save_payment_method=user.save_payment_method,
                payment_method_id=user.payment_method_id,
            )

            Payment.objects.create(
                user=user,
                tariff=tariff,
                amount=amount,
                status=payment_data['status'],
                yookassa_payment_id=payment_data['id'],
                confirmation_url=payment_data.get('confirmation_url'),
                payment_period=user.payment_period
            )

            days_count = 365 if user.payment_period == 'yearly' else 30
            user.tariff_start_date = timezone.now()
            user.tariff_expiration_date = timezone.now() + timedelta(days=days_count)
            user.save()

            LOGGER.info(f"Рекуррентный платёж успешно создан для пользователя {user.id}.")