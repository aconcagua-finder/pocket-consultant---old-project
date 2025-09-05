from django.db import models
from django.conf import settings
from django.utils import timezone
from datetime import timedelta


class MarketingServiceCategory(models.Model):
    """Категории услуг для кросс-маркетинга"""
    name = models.CharField(max_length=255, verbose_name='Название категории')
    keywords = models.TextField(help_text='Ключевые слова для классификации, через запятую')
    service_url = models.URLField(verbose_name='Ссылка на услугу')
    service_title = models.CharField(max_length=255, verbose_name='Название услуги для отображения')
    domain_type = models.CharField(
        max_length=20, 
        choices=[('cfu', 'ЦФУГРУПП.РФ'), ('cfunalog', 'cfunalog.ru')],
        verbose_name='Домен'
    )
    is_active = models.BooleanField(default=True, verbose_name='Активна')
    has_promo = models.BooleanField(default=False, verbose_name='Есть промокод')
    promo_code = models.CharField(max_length=50, blank=True, null=True, verbose_name='Промокод')
    promo_text = models.TextField(blank=True, null=True, verbose_name='Текст с промокодом')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Категория услуг маркетинга'
        verbose_name_plural = 'Категории услуг маркетинга'
        ordering = ['domain_type', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_domain_type_display()})"


class MarketingAdDisplay(models.Model):
    """Отслеживание показов рекламы пользователям"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.CASCADE,
        related_name='marketing_displays'
    )
    conversation = models.ForeignKey(
        'chat.Conversation',
        on_delete=models.CASCADE,
        related_name='marketing_displays'
    )
    message = models.ForeignKey(
        'chat.Message',
        on_delete=models.CASCADE,
        related_name='marketing_displays'
    )
    service_category = models.ForeignKey(
        MarketingServiceCategory,
        on_delete=models.CASCADE,
        related_name='displays'
    )
    display_type = models.CharField(
        max_length=20,
        choices=[
            ('recommendation', 'Рекомендация'),
            ('users_also', 'Пользователи также обращались')
        ],
        verbose_name='Тип отображения'
    )
    displayed_at = models.DateTimeField(auto_now_add=True)
    clicked = models.BooleanField(default=False, verbose_name='Был клик')
    clicked_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        verbose_name = 'Показ рекламы'
        verbose_name_plural = 'Показы рекламы'
        ordering = ['-displayed_at']
        indexes = [
            models.Index(fields=['user', 'displayed_at']),
            models.Index(fields=['conversation', 'displayed_at']),
        ]

    def __str__(self):
        return f"Показ {self.service_category.name} для {self.user} в {self.displayed_at}"

    @classmethod
    def can_show_ad_to_user(cls, user):
        """Проверяет, можно ли показать рекламу пользователю (не чаще раза в 3 часа)"""
        three_hours_ago = timezone.now() - timedelta(hours=3)
        recent_displays = cls.objects.filter(
            user=user,
            displayed_at__gte=three_hours_ago
        ).exists()
        return not recent_displays

    @classmethod
    def has_ad_in_conversation(cls, conversation):
        """Проверяет, была ли уже показана реклама в этом диалоге"""
        return cls.objects.filter(conversation=conversation).exists()