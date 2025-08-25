from django.contrib import admin
from .models import Conversation, Message, Feedback, Citation
from .models_marketing import MarketingServiceCategory, MarketingAdDisplay


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ('created_at',)
    fields = ('content', 'is_user', 'created_at')
    can_delete = False
    
    def has_add_permission(self, request, obj=None):
        return False

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ('user', 'created_at', 'updated_at', 'message_count')
    list_filter = ('created_at', 'updated_at')
    search_fields = ('user__email', 'user__username')
    readonly_fields = ('created_at', 'updated_at')
    inlines = [MessageInline]
    
    def message_count(self, obj):
        return obj.messages.count()
    message_count.short_description = 'Количество сообщений'


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('message', 'rating', 'comment', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('rating',)


@admin.register(Citation)
class CitationAdmin(admin.ModelAdmin):
    list_display = ('content', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('content', 'created_at', 'message')



class CitationInline(admin.TabularInline):  # Или admin.StackedInline
    model = Message.citations.through  # Используем промежуточную таблицу
    extra = 0  # Не показывать пустые поля
    verbose_name = "Цитата"
    verbose_name_plural = "Цитаты"


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    inlines = [CitationInline]  # Добавляем inline
    list_display = ('conversation', 'content', 'is_user', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('content',)
    readonly_fields = ('created_at',)


@admin.register(MarketingServiceCategory)
class MarketingServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'domain_type', 'is_active', 'has_promo', 'created_at']
    list_filter = ['domain_type', 'is_active', 'has_promo']
    search_fields = ['name', 'keywords', 'service_title']
    ordering = ['domain_type', 'name']


@admin.register(MarketingAdDisplay)
class MarketingAdDisplayAdmin(admin.ModelAdmin):
    list_display = ['user', 'service_category', 'display_type', 'displayed_at', 'clicked']
    list_filter = ['display_type', 'clicked', 'displayed_at']
    search_fields = ['user__email', 'service_category__name']
    date_hierarchy = 'displayed_at'
    ordering = ['-displayed_at']
