from datetime import timedelta
from django.utils import timezone

from legal_ai.payments.models import Tariff
from legal_ai.users.models import User
from legal_ai.settings import LOGGER


class TariffService:

    @staticmethod
    def set_tariff(user: User, tariff_name: str, tariff_duration: int = 30):
        """
        Устанавливает тариф пользователя.
        :param user: Пользователь, которому нужно установить тариф.
        :param tariff_name: Название тарифа, который нужно установить.
        :param tariff_duration: Длительность тарифа в днях. По умолчанию 30 дней.
        """
        try:
            tariff = Tariff.objects.get(name=tariff_name)
        except Tariff.DoesNotExist:
            LOGGER.error(f"Тариф с названием {tariff_name} не найден.")
            return

        user.tariff_start_date = timezone.now()
        user.tariff = tariff
        user.base_query_quantity = tariff.query_limit
        user.tariff_change_date = timezone.now()
        user.tariff_expiration_date = user.tariff_start_date + timedelta(days=tariff_duration)
        user.save()
