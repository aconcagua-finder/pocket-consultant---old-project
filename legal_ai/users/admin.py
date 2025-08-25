from .models import User, BonusHistory, Feedback

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    # Поля, отображаемые в списке пользователей
    list_display = (
        'email',
        'username',
        'privacy_policy_accepted',
        'public_offer_accepted',
        'save_payment_method',
        'payment_method',
        'is_staff',
        'is_active',
        'created_at',
        'last_login',
        'tariff',  # Текущий тариф
        'tariff_start_date',  # Дата начала тарифа
        'tariff_expiration_date',  # Срок действия тарифа
    )

    # Фильтры для списка пользователей
    list_filter = (
        'promo_code',  # Фильтр по промокоду
        'is_staff',
        'is_active',
        'created_at',
        'tariff',  # Фильтр по тарифу
        'tariff_expiration_date',  # Фильтр по сроку действия тарифа
    )

    # Поля для поиска
    search_fields = ('email', 'username')

    # Сортировка по умолчанию
    ordering = ('-created_at',)

    # Группировка полей в форме редактирования
    fieldsets = (
        (None, {'fields': ('email', 'username', 'password', 'privacy_policy_accepted', 'public_offer_accepted')}),
        ('Персональная информация', {'fields': ('first_name', 'last_name')}),
        ('Права доступа', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Реферальная система', {
            'fields': (
                'promo_code',
                'referral_link',
                'referrer',
                'referrer_query_quantity',
                'base_query_quantity',
            )
        }),
        ('Тарифы', {  # Новый раздел для тарифов
            'fields': (
                'tariff',  # Текущий тариф
                'tariff_start_date',  # Дата начала тарифа
                'tariff_expiration_date',  # Срок действия тарифа
                'tariff_change_date',  # Дата смены тарифа
            )
        }),
        ('Дополнительная информация', {'fields': (
            'date_joined',
            'save_payment_method',
            'payment_method',
        )}),
    )

    # Поля для формы создания нового пользователя
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'password1', 'password2'),
        }),
    )


@admin.register(BonusHistory)
class BonusHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'get_bonus_type_display', 'amount', 'created_at')
    list_filter = ('bonus_type', 'created_at')
    search_fields = ('user__email',)


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('user', 'feedback_text', 'created_at')
    list_filter = ('user', 'created_at')
    search_fields = ('user',)