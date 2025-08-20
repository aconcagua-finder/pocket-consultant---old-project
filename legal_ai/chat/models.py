from django.db import models
from django.conf import settings


class Conversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    is_expert = models.BooleanField(default=False)  # Добавляем поле is_expert
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']


class Citation(models.Model):
    content = models.TextField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    content = models.TextField()
    citations = models.ManyToManyField(Citation, related_name='messages')
    is_user = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']


    class Meta:
        ordering = ['-created_at']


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
