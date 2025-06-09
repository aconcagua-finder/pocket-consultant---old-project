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


    def create_payment(self, amount, description, return_url, currency, idempotence_key, user_email=None,
                       metadata=None):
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
                "metadata": metadata or {}
            }

            # Add email receipt if provided
            if user_email:
                payment_data["receipt"] = {
                    "customer": {
                        "email": user_email
                    },
                    "items": [
                        {
                            "description": description,
                            "quantity": "1",
                            "amount": {
                                "value": str(amount),
                                "currency": "RUB"
                            },
                            "vat_code": "1",
                            "payment_subject": "service",
                            "payment_mode": "full_payment"
                        }
                    ]
                }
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
            return {
                "id": payment.id,
                "status": payment.status,
                "paid": payment.paid,
                "amount": payment.amount.value,
                "currency": payment.amount.currency,
                "created_at": payment.created_at
            }
        except Exception as e:
            raise ValueError(f"Ошибка при получении статуса платежа: {str(e)}") from e

    def cleanup_expired_unpaid_payments(self):
        expired_unpaid_payments = Payment.objects.filter(status='pending')
        for payment in expired_unpaid_payments:
            payment_data = self.get_payment_status(payment.yookassa_payment_id)
            if payment_data['status'] == 'pending':
                payment.delete()
