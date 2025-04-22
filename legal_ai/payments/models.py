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