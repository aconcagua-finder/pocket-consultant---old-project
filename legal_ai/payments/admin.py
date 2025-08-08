from django.contrib import admin
from .models import Tariff, Payment


@admin.register(Tariff)
class TariffAdmin(admin.ModelAdmin):
    # Поля, которые будут отображаться в списке объектов
    list_display = ('name', 'price_per_month', 'price_per_year', 'query_limit', 'created_at', 'updated_at')

    # Поля, по которым можно выполнять поиск
    search_fields = ('name', 'description')

    # Поля, по которым можно фильтровать объекты
    list_filter = ('price_per_month', 'price_per_year', 'query_limit', 'created_at')

    # Поля, которые можно редактировать прямо в списке
    list_editable = ('price_per_month', 'price_per_year', 'query_limit')

    # Поля, которые будут отображаться в форме создания/редактирования
    fieldsets = (
        ('Основная информация', {
            'fields': ('name', 'description', 'query_limit')
        }),
        ('Цены', {
            'fields': ('price_per_month', 'price_per_year'),
        }),
        ('Даты', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),  # Скрыть блок по умолчанию
        }),
    )

    # Поля только для чтения
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'internal_id',
        'user',
        'tariff',
        'amount',
        'status',
        'payment_period',
        'created_at',
        'updated_at',
        'yookassa_payment_id',
        'confirmation_url'
    )
    list_filter = (
        'status',
        'payment_period',
        'created_at',
        'updated_at'
    )
    search_fields = (
        'internal_id',
        'user__email',  # Поиск по email пользователя
        'yookassa_payment_id'
    )
    readonly_fields = (
        'internal_id',
        'created_at',
        'updated_at',
        'yookassa_payment_id',
        'confirmation_url'
    )
    fieldsets = (
        ('Основная информация', {
            'fields': (
                'internal_id',
                'user',
                'tariff',
                'amount',
                'status',
                'payment_period'
            )
        }),
        ('Данные YooKassa', {
            'fields': (
                'yookassa_payment_id',
                'confirmation_url'
            )
        }),
        ('Временные метки', {
            'fields': (
                'created_at',
                'updated_at'
            )
        }),
    )