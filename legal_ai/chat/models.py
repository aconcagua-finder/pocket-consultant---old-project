from django.db import models
from django.conf import settings

class Conversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
    
    def get_message_history(self, limit=15):
        """
        Получает историю сообщений в виде пар вопрос-ответ, исключая отказы.
        """
        messages = self.messages.order_by('created_at')
        
        pairs = []
        user_message = None
        
        for message in messages:
            if message.is_user:
                user_message = message
            elif user_message is not None:
                if not message.content.startswith('[REFUSAL]'):
                    ai_content = message.content_compressed if message.content_compressed else message.content
                    pairs.append((user_message.content, ai_content))
                user_message = None

        if user_message is not None:
            pairs.append((user_message.content, None))
        
        return pairs[-limit:] if limit else pairs
    
    def format_message_history_for_api(self, current_user_message: str, limit=15):
        """
        Форматирует историю сообщений для отправки в API языковых моделей.
        """
        history_pairs = self.get_message_history(limit=limit)
        formatted_messages = []
        
        for user_content, ai_content in history_pairs:
            formatted_messages.append({
                "role": "user",
                "content": user_content
            })
            if ai_content:
                formatted_messages.append({
                    "role": "assistant", 
                    "content": ai_content
                })
        
        formatted_messages.append({
            "role": "user",
            "content": current_user_message
        })
        
        return formatted_messages

class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    content = models.TextField()
    content_compressed = models.TextField(null=True, blank=True)
    is_user = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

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