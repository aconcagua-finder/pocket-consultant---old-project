from django.db import models
from django.conf import settings


class Conversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    is_expert = models.BooleanField(default=False)  # Добавляем поле is_expert
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted = models.DateTimeField(db_index=True, editable=False, null=True)
    deleted_by_cascade = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ['-updated_at']
    
    def format_message_history_for_api(self, current_message: str, limit: int = 15) -> list:
        """
        Форматирует историю сообщений для отправки в API
        
        Args:
            current_message: текущее сообщение пользователя
            limit: максимальное количество пар сообщений для включения
            
        Returns:
            Список сообщений в формате для API
        """
        messages = []
        all_messages = list(self.messages.order_by('created_at'))
        
        # Формируем пары сообщений (user -> assistant)
        message_pairs = []
        i = 0
        while i < len(all_messages) - 1:
            current_msg = all_messages[i]
            next_msg = all_messages[i + 1]
            
            # Ищем пару user -> assistant
            if current_msg.is_user and not next_msg.is_user:
                # Пропускаем отказы
                if '[REFUSAL]' not in next_msg.content:
                    message_pairs.append({
                        'user': current_msg.content,
                        'assistant': next_msg.get_clean_content()
                    })
                i += 2
            else:
                i += 1
        
        # Берем последние N пар
        recent_pairs = message_pairs[-limit:] if len(message_pairs) > limit else message_pairs
        
        # Формируем список сообщений для API
        for pair in recent_pairs:
            messages.append({"role": "user", "content": pair['user']})
            messages.append({"role": "assistant", "content": pair['assistant']})
        
        # Добавляем текущее сообщение
        messages.append({"role": "user", "content": current_message})
        
        return messages


class Citation(models.Model):
    content = models.TextField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    content = models.TextField()
    content_compressed = models.TextField(blank=True, null=True)  # Сжатая версия для контекста
    citations = models.ManyToManyField(Citation, related_name='messages')
    is_user = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    deleted = models.DateTimeField(db_index=True, editable=False, null=True)
    deleted_by_cascade = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ['created_at']
    
    def get_clean_content(self):
        """Возвращает сжатое содержимое если есть, иначе оригинальное"""
        if self.content_compressed:
            return self.content_compressed
        return self.content
    
    def should_compress(self):
        """Определяет, нужно ли сжимать сообщение"""
        # Сжимаем только ответы AI длиннее 1000 символов
        if not self.is_user and len(self.content) > 1000:
            return True
        return False


class Feedback(models.Model):
    RATING_CHOICES = (
        ('good', 'Хорошо'),
        ('bad', 'Плохо'),
    )
    message = models.ForeignKey(Message, related_name='feedbacks', on_delete=models.CASCADE)
    rating = models.CharField(max_length=4, choices=RATING_CHOICES)
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feedback {self.id} for Message {self.message.id}: {self.rating}"


class UserConversationSettings(models.Model):
    """Пользовательские настройки для каждого чата"""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE)
    custom_title = models.CharField(max_length=255, blank=True, null=True)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(blank=True, null=True)
    is_favorite = models.BooleanField(default=False)
    favorited_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('user', 'conversation')
        verbose_name = 'Пользовательские настройки чата'
        verbose_name_plural = 'Пользовательские настройки чатов'
    
    def __str__(self):
        return f"Settings for {self.user} - Conversation {self.conversation.id}"


class LLMmodelSettinge(models.Model):
    api_key = models.CharField(max_length=255)
    system_prompt = models.TextField()
    url = models.URLField()
    model_name = models.CharField(max_length=100)
    temp = models.FloatField(default=0.5)
    top_p = models.FloatField(default=1)
    output_length = models.IntegerField(default=5000)

    class Meta:
        verbose_name = 'Настройки LLM'


# Импортируем модели маркетинга
from .models_marketing import MarketingServiceCategory, MarketingAdDisplay
