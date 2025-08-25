import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils.translation import gettext_lazy as _

from legal_ai.settings import BASE_URL


class User(AbstractUser):
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True, verbose_name='Номер телефона')  # Телефон пользователя
    privacy_policy_accepted = models.BooleanField(default=False)  # Принял ли пользователь политику конфиденциальности
    public_offer_accepted = models.BooleanField(default=False)  # Принял ли пользователь условия пользования сервисом
    promo_code = models.CharField(max_length=50, blank=True, null=True)  # Промокод
    referral_link = models.CharField(max_length=200, blank=True, null=True)  # Реферальная ссылка
    referrer = models.ForeignKey('self', on_delete=models.SET_NULL, blank=True, null=True)  # Реферер
    referrer_query_quantity = models.IntegerField(default=0)  # Количество бонусных запросов
    base_query_quantity = models.IntegerField(default=0)  # Количество базовых запросов
    created_at = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(auto_now=True)
    uuid = models.UUIDField(default=uuid.uuid4, editable=False)  # Уникальный UUID для пользователя

    # Связь с моделью Tariff из приложения payments
    tariff = models.ForeignKey(
        'payments.Tariff',  # Используем строковое представление для связи между приложениями
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        verbose_name=_('Текущий тариф')
    )

    # Поле для хранения срока действия тарифа
    tariff_expiration_date = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name=_('Срок действия тарифа')
    )

    # Дата начала действия текущего тарифа
    tariff_start_date = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name=_('Дата начала тарифа')
    )

    # Дата последней смены тарифа
    tariff_change_date = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name=_('Дата смены тарифа')
    )

    save_payment_method = models.BooleanField(default=False)
    payment_method = models.CharField(max_length=100, blank=True, null=True)

    def __str__(self):
        return self.email

    def generate_referral_link(self):
        """Генерация реферальной ссылки."""
        if not self.referral_link:
            # Генерируем ссылку на основе UUID пользователя
            self.referral_link = f"{BASE_URL}/users/register?ref={self.uuid}"
            self.save()

    def add_bonus_queries(self, is_referrer=False):
        """Начисление бонусных запросов."""
        if is_referrer:
            self.referrer_query_quantity += 10  # Начисляем +10 запросов рефереру
            bonus_type = 'referrer_bonus'
            amount = 10
        else:
            self.referrer_query_quantity += 5  # Начисляем +5 запросов рефералу
            bonus_type = 'referral_bonus'
            amount = 5

        # Создаём запись в истории начислений
        BonusHistory.objects.create(
            user=self,
            bonus_type=bonus_type,
            amount=amount
        )
        self.save()


@receiver(post_save, sender=User)
def handle_user_registration(sender, instance, created, **kwargs):
    """
    Обработка событий после сохранения пользователя.
    - Генерация реферальной ссылки.
    - Начисление бонусов за регистрацию по реферальной ссылке.
    """
    if created:
        # Генерация реферальной ссылки для нового пользователя
        instance.generate_referral_link()
        #
        # # Проверка, был ли пользователь зарегистрирован по реферальной ссылке
        # referrer_uuid = getattr(instance, 'referrer_uuid', None)
        # if referrer_uuid:
        #     try:
        #         referrer = User.objects.get(uuid=referrer_uuid)
        #         # Привязываем реферера к рефералу
        #         instance.referrer = referrer
        #         instance.save()
        #
        #         # Начисляем бонусы рефереру (+10 запросов)
        #         referrer.add_bonus_queries(is_referrer=True)
        #
        #         # Начисляем бонусы рефералу (+5 запросов)
        #         instance.add_bonus_queries(is_referrer=False)
        #
        #     except User.DoesNotExist:
        #         pass


class BonusHistory(models.Model):
    user = models.ForeignKey(
        'User',
        on_delete=models.CASCADE,
        related_name='bonus_history',
        verbose_name=_('Пользователь')
    )
    bonus_type = models.CharField(
        max_length=50,
        choices=[
            ('referrer_bonus', 'Бонус рефереру'),
            ('referral_bonus', 'Бонус рефералу'),
        ],
        verbose_name=_('Тип бонуса')
    )
    amount = models.PositiveIntegerField(
        default=0,
        verbose_name=_('Количество бонусных запросов')
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('Дата начисления')
    )

    class Meta:
        verbose_name = _('История начисления бонусов')
        verbose_name_plural = _('История начисления бонусов')

    def __str__(self):
        return f"{self.user.email} - {self.get_bonus_type_display()} (+{self.amount})"


class Feedback(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='feedbacks',
        verbose_name=_('Пользователь')
    )
    feedback_text = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Отзыв от {self.user}"

    class Meta:
        verbose_name = _('Отзыв о сервисе')
        verbose_name_plural = _('Отзывы о сервисе')
