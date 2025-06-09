import uuid
from django.db import models


class Tariff(models.Model):

    name = models.CharField(verbose_name="Название тарифа", max_length=255)
    description = models.TextField(verbose_name='Описание тарифа')
    price_per_month = models.DecimalField(verbose_name='Стоимость тарифа за месяц',
                                          default=0, max_digits=18, decimal_places=6)
    price_per_year = models.DecimalField(verbose_name='Стоимость тарифа за год',
                                         default=0, max_digits=18, decimal_places=6)
    query_limit = models.IntegerField(verbose_name='Лимит запросов', default=5)

    created_at = models.DateTimeField(verbose_name='Создан', auto_now_add=True)
    updated_at = models.DateTimeField(verbose_name='Изменен', blank=True, null=True, auto_now_add=False, auto_now=True)

    def __str__(self):
        return self.name


class Payment(models.Model):

    YOOKASSA_STATUS_CHOICES = [
        ('pending', 'Ожидает оплаты'),
        ('waiting_for_capture', 'Ожидает подтверждения'),
        ('succeeded', 'Успешно оплачен'),
        ('canceled', 'Отменен'),
    ]

    PAYMENT_PERIOD_CHOICES = [
        ('monthly', 'Месячный'),
        ('yearly', 'Годовой'),
    ]

    internal_id = models.UUIDField(default=uuid.uuid4, editable=False)

    user = models.ForeignKey(
        'users.User',
        on_delete=models.DO_NOTHING,
        related_name='payments',
        verbose_name='Пользователь Telegram'
    )
    tariff = models.ForeignKey(
        Tariff,
        on_delete=models.DO_NOTHING,
        related_name='payments',
        verbose_name='Тариф'
    )
    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        verbose_name='Сумма платежа'
    )
    status = models.CharField(
        max_length=20,
        choices=YOOKASSA_STATUS_CHOICES,
        blank=True,
        null=True,
        verbose_name='Статус платежа в YooKassa'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Дата обновления'
    )
    yookassa_payment_id = models.CharField(
        max_length=100,
        unique=True,
        verbose_name='ID платежа в YooKassa'
    )
    confirmation_url = models.URLField(
        blank=True,
        null=True,
        verbose_name='URL подтверждения платежа'
    )

    payment_period = models.CharField(verbose_name='Период оплаты', max_length=20, choices=PAYMENT_PERIOD_CHOICES)


    class Meta:
        verbose_name = 'Платеж'
        verbose_name_plural = 'Платежи'

    def __str__(self):
        return f'Payment {self.internal_id} by {self.user}'
