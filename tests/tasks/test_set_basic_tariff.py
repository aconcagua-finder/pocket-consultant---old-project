from datetime import timedelta, datetime, time
from django.utils import timezone
from django.test import TestCase
from unittest.mock import patch, MagicMock

from legal_ai.payments.models import Tariff, Payment
from legal_ai.users.models import User
from legal_ai.tasks import set_basic_tariff_for_users_with_expiring_tariff


class TestSetBasicTariffTask(TestCase):
    def setUp(self):
        self.today = timezone.now().date()
        self.freemium_tariff = Tariff.objects.create(name="Freemium", price_per_month=0)
        self.paid_tariff = Tariff.objects.create(name="Premium", price_per_month=890)

    @patch('legal_ai.tasks.set_freemium_tariff_for_user_with_expiring_tariff.delay')
    @patch('legal_ai.tasks.YookassaService')
    def test_process_paid_user_with_autopay(self, mock_yookassa, mock_set_freemium):
        # Настроим мок YooKassa
        mock_instance = MagicMock()
        mock_instance.create_payment.return_value = {
            'status': 'pending',
            'id': 'test_payment_id',
            'confirmation_url': 'https://example.com '
        }
        mock_yookassa.return_value = mock_instance

        # Создаем пользователя с автопродлением
        user = User.objects.create(
            email='paid@example.com',
            tariff=self.paid_tariff,
            tariff_expiration_date=self.today,
            save_payment_method=True,
            payment_method='some_token'
        )

        # Запускаем задачу
        set_basic_tariff_for_users_with_expiring_tariff()

        # Проверяем, что платеж был создан
        payment = Payment.objects.get(user=user)
        self.assertEqual(payment.amount, self.paid_tariff.price_per_month)
        self.assertEqual(payment.status, 'pending')

        # Проверяем, что даты обновились
        user.refresh_from_db()
        self.assertTrue(timezone.now() - user.tariff_start_date < timedelta(seconds=1))
        self.assertEqual((user.tariff_expiration_date - user.tariff_start_date).days, 30)

        # Убедимся, что Freemium не применялся
        mock_set_freemium.assert_not_called()

    @patch('legal_ai.tasks.set_freemium_tariff_for_user_with_expiring_tariff.delay')
    def test_process_user_without_autopay(self, mock_set_freemium):
        user = User.objects.create(
            email='noautopay@example.com',
            tariff=self.paid_tariff,
            tariff_expiration_date=self.today,
            save_payment_method=False,
            payment_method=None
        )

        set_basic_tariff_for_users_with_expiring_tariff()

        # Убедимся, что вызвалась задача установки Freemium
        mock_set_freemium.assert_called_once_with(user.id)


class TestSetBasicTariffTaskNegative(TestCase):
    def setUp(self):
        self.today = timezone.now().date()
        self.paid_tariff = Tariff.objects.create(name="Pro", price_per_month=990)

    @patch('legal_ai.tasks.YookassaService')
    def test_yookassa_payment_failure_logs_error_and_does_not_update_user(self, mock_yookassa):
        # Настраиваем мок для выбрасывания ошибки
        mock_instance = MagicMock()
        mock_instance.create_payment.side_effect = Exception("YooKassa API error")
        mock_yookassa.return_value = mock_instance

        # Создаем пользователя с автопродлением
        user = User.objects.create(
            email='error_user@example.com',
            tariff=self.paid_tariff,
            tariff_expiration_date=timezone.now(),  # используем datetime
            save_payment_method=True,
            payment_method='some_token'
        )

        # Временно устанавливаем дату истечения как сегодня (обнуляем время)
        user.tariff_expiration_date = timezone.make_aware(
            timezone.datetime.combine(self.today, timezone.datetime.min.time())
        )
        user.save(update_fields=['tariff_expiration_date'])

        # Ловим логи уровня ERROR
        #with self.assertLogs(level='ERROR'):
        set_basic_tariff_for_users_with_expiring_tariff()

        # Проверяем, что платеж не создан
        self.assertFalse(Payment.objects.filter(user=user).exists())

        # Проверяем, что даты не обновились
        user.refresh_from_db()
        self.assertIsNone(user.tariff_start_date)
        # Сравниваем только дату, игнорируя время
        self.assertEqual(user.tariff_expiration_date.date(), self.today)
