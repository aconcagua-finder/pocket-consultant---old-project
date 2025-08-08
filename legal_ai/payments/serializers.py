from rest_framework import serializers


class TariffAddedSerializer(serializers.Serializer):
    """
    Сериалайзер для обновления в БД данных о тарифе пользователя.
    """
    tariff_name = serializers.CharField(max_length=30)
    payment_period = serializers.CharField(max_length=30)