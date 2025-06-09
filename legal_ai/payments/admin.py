from django.contrib import admin
from .models import Tariff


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

