from django.db import models
from django.conf import settings

class Conversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    content = models.TextField()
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