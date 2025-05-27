from django.db import models
from django.conf import settings
from legal_ai.settings import LOGGER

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
        recent_messages_count = limit * 4 
        messages = self.messages.order_by('-created_at')[:recent_messages_count]
        messages = list(reversed(messages)) 
        
        pairs = []
        user_message = None
        
        for message in messages:
            if message.is_user:
                user_message = message
            elif user_message is not None:
                # 🔍 ИСКЛЮЧАЕМ ОТКАЗЫ И ПРОВЕРЯЕМ КОНТЕНТ
                if not message.content.startswith('[REFUSAL]'):
                    # Используем сжатое содержимое если есть, иначе оригинальное
                    ai_content = message.content_compressed if message.content_compressed else message.content
                    
                    # Проверяем что контент не пустой
                    if ai_content and ai_content.strip() and len(ai_content.strip()) > 5:
                        pairs.append((user_message.content, ai_content.strip()))
                    else:
                        LOGGER.warning(f'Пропускаем AI сообщение {message.id} - пустое или слишком короткое')
                else:
                    LOGGER.debug(f'Пропускаем отказ от AI сообщения {message.id}')
                user_message = None

        
        limited_pairs = pairs[-limit:] if limit else pairs
        LOGGER.debug(f'get_message_history возвращает {len(limited_pairs)} пар')
        
        return limited_pairs
    
    def format_message_history_for_api(self, current_user_message: str, limit=15):
        """
        Форматирует историю сообщений для отправки в API языковых моделей.
        ВАЖНО: Соблюдаем чередование ролей user → assistant → user → assistant
        """
        history_pairs = self.get_message_history(limit=limit)
        formatted_messages = []
        
        LOGGER.debug(f'Formatting {len(history_pairs)} message pairs for API')
        
        for i, (user_content, ai_content) in enumerate(history_pairs):
            # 🔍 ПРОВЕРЯЕМ КОНТЕНТ ПОЛЬЗОВАТЕЛЯ
            if not user_content or not user_content.strip():
                LOGGER.warning(f'Пустое сообщение пользователя в паре {i}, пропускаем')
                continue
            
            # 🔍 ПРОВЕРЯЕМ КОНТЕНТ AI
            if not ai_content or not ai_content.strip():
                LOGGER.debug(f'Пустой AI контент в паре {i}, пропускаем ВСЮ ПАРУ')
                continue  # ← КЛЮЧЕВОЕ ИЗМЕНЕНИЕ: пропускаем всю пару!
                
            # Очищаем контент пользователя
            clean_user_content = user_content.strip()
            
            # Очищаем контент AI
            clean_ai_content = ai_content.strip()
            
            # Удаляем служебные метки из AI ответа
            prefixes_to_remove = ['[ANSWER]', '[REFUSAL]', '[ASK]']
            for prefix in prefixes_to_remove:
                if clean_ai_content.startswith(prefix):
                    clean_ai_content = clean_ai_content[len(prefix):].strip()
            
            # Проверяем что после очистки AI контент не пустой
            if not clean_ai_content or len(clean_ai_content) < 5:
                LOGGER.debug(f'AI контент слишком короткий после очистки в паре {i}: "{clean_ai_content}"')
                continue  # ← Пропускаем всю пару если AI контент некачественный
            
            # ✅ ДОБАВЛЯЕМ ПАРУ: user → assistant
            formatted_messages.append({
                "role": "user",
                "content": clean_user_content
            })
            
            formatted_messages.append({
                "role": "assistant", 
                "content": clean_ai_content
            })
            
            LOGGER.debug(f'✅ Добавлена пара {i}: user({len(clean_user_content)}) → assistant({len(clean_ai_content)})')
        
        # ✅ ДОБАВЛЯЕМ ТЕКУЩЕЕ СООБЩЕНИЕ ПОЛЬЗОВАТЕЛЯ
        if current_user_message and current_user_message.strip():
            formatted_messages.append({
                "role": "user",
                "content": current_user_message.strip()
            })
            LOGGER.debug(f'✅ Добавлено текущее сообщение: user({len(current_user_message)})')
        else:
            LOGGER.error('Текущее сообщение пользователя пустое!')
        
        # 🔍 ФИНАЛЬНАЯ ПРОВЕРКА ЧЕРЕДОВАНИЯ РОЛЕЙ
        LOGGER.debug(f'Итоговое количество сообщений для API: {len(formatted_messages)}')
        
        last_role = None
        for i, msg in enumerate(formatted_messages):
            role = msg.get('role')
            content_length = len(msg.get('content', ''))
            
            if role == last_role and i > 0:  # Проверяем что роли не повторяются
                LOGGER.error(f'🚨 НАРУШЕНИЕ ЧЕРЕДОВАНИЯ! Сообщение {i}: role={role} (предыдущее тоже {last_role})')
            
            LOGGER.debug(f'✅ Сообщение {i}: role={role}, длина={content_length}')
            last_role = role
        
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