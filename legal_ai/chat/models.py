from safedelete.models import SafeDeleteModel, SOFT_DELETE, SOFT_DELETE_CASCADE
from safedelete.managers import SafeDeleteManager
from django.db import models
from django.conf import settings
from loguru import logger

LOGGER = logger


class ConversationManager(SafeDeleteManager):
    """Менеджер для оптимизированных запросов к диалогам"""

    def get_user_conversations(self, user, limit=30):
        """Получить последние диалоги пользователя с предзагрузкой первого сообщения"""
        return self.filter(user=user).prefetch_related(
            models.Prefetch(
                'messages',
                queryset=Message.objects.order_by('created_at')[:1],
                to_attr='first_message_list'
            )
        ).order_by('-updated_at')[:limit]

    def create_with_message(self, user, message_content):
        """Создать новый диалог с первым сообщением пользователя"""
        conversation = self.create(user=user)
        conversation.create_message(content=message_content, is_user=True)
        return conversation


class Conversation(SafeDeleteModel):
    """Модель диалога между пользователем и AI"""

    _safedelete_policy = SOFT_DELETE_CASCADE

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    is_expert = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ConversationManager()
    all_objects = SafeDeleteManager()

    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['user', '-updated_at']),
        ]

    def create_message(self, content, is_user=True):
        """Создать новое сообщение в диалоге"""
        return self.messages.create(
            content=content,
            is_user=is_user
        )

    def get_message_history(self, limit=15):
        """
        Получает историю сообщений в виде пар вопрос-ответ, исключая отказы.
        Возвращает список кортежей (user_content, ai_content).
        """
        # Загружаем больше сообщений для обеспечения нужного количества качественных пар
        recent_messages_count = limit * 4
        messages = list(self.messages.order_by('-created_at')[:recent_messages_count])
        messages.reverse()  # Восстанавливаем хронологический порядок

        pairs = []
        i = 0

        while i < len(messages) - 1 and len(pairs) < limit:
            current_msg = messages[i]
            next_msg = messages[i + 1]

            # Ищем пару user -> assistant
            if current_msg.is_user and not next_msg.is_user:
                # Проверяем качество пары
                if self._is_valid_message_pair(current_msg, next_msg):
                    pairs.append((current_msg.content, next_msg.get_clean_content()))
                    i += 2  # Переходим к следующей паре
                else:
                    i += 1  # Пропускаем некачественную пару
            else:
                i += 1

        LOGGER.debug(f'get_message_history возвращает {len(pairs)} пар из {len(messages)} сообщений')
        return pairs

    def _is_valid_message_pair(self, user_msg, ai_msg):
        """Проверяет, является ли пара сообщений валидной для контекста"""
        # Проверяем сообщение пользователя
        if not user_msg.content or not user_msg.content.strip():
            LOGGER.warning(f'Пустое сообщение пользователя {user_msg.id}')
            return False

        # Проверяем AI сообщение
        if ai_msg.content.startswith('[REFUSAL]'):
            LOGGER.debug(f'Пропускаем отказ от AI сообщения {ai_msg.id}')
            return False

        # Используем сжатое содержимое если есть, иначе оригинальное
        ai_content = ai_msg.get_clean_content()

        if not ai_content or len(ai_content) < 5:
            LOGGER.warning(f'AI сообщение {ai_msg.id} слишком короткое или пустое')
            return False

        return True

    def format_message_history_for_api(self, current_user_message: str, limit=15):
        """
        Форматирует историю сообщений для отправки в API языковых моделей.
        Гарантирует правильное чередование ролей user → assistant.
        """
        history_pairs = self.get_message_history(limit=limit)
        formatted_messages = []

        LOGGER.debug(f'Formatting {len(history_pairs)} message pairs for API')

        # Добавляем пары из истории
        for i, (user_content, ai_content) in enumerate(history_pairs):
            formatted_messages.extend([
                {"role": "user", "content": user_content.strip()},
                {"role": "assistant", "content": ai_content.strip()}
            ])
            LOGGER.debug(f'✅ Добавлена пара {i}: user({len(user_content)}) → assistant({len(ai_content)})')

        # Добавляем текущее сообщение пользователя
        if current_user_message and current_user_message.strip():
            formatted_messages.append({
                "role": "user",
                "content": current_user_message.strip()
            })
            LOGGER.debug(f'✅ Добавлено текущее сообщение: user({len(current_user_message)})')
        else:
            LOGGER.error('Текущее сообщение пользователя пустое!')

        # Финальная проверка чередования ролей (только в debug режиме)
        if settings.DEBUG:
            self._validate_message_alternation(formatted_messages)

        return formatted_messages

    def _validate_message_alternation(self, messages):
        """Проверяет правильность чередования ролей в сообщениях"""
        last_role = None
        for i, msg in enumerate(messages):
            role = msg.get('role')
            if role == last_role and i > 0:
                LOGGER.error(f'🚨 НАРУШЕНИЕ ЧЕРЕДОВАНИЯ! Сообщение {i}: role={role} (предыдущее тоже {last_role})')
            last_role = role


class Citation(models.Model):
    content = models.TextField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Message(SafeDeleteModel):
    """Модель сообщения в диалоге"""

    _safedelete_policy = SOFT_DELETE

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    content = models.TextField()
    content_compressed = models.TextField(null=True, blank=True)
    citations = models.ManyToManyField(Citation, related_name='messages')
    is_user = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['conversation', 'created_at']),
            models.Index(fields=['conversation', 'is_user', 'created_at']),
        ]

    def get_clean_content(self):
        """
        Возвращает очищенное содержимое сообщения.
        Использует сжатую версию если доступна, иначе оригинальную.
        Удаляет служебные метки.
        """
        content = self.content_compressed if self.content_compressed else self.content

        # Удаляем служебные метки
        prefixes_to_remove = ['[ANSWER]', '[REFUSAL]', '[ASK]']
        for prefix in prefixes_to_remove:
            if content.startswith(prefix):
                content = content[len(prefix):].strip()

        return content

    def should_compress(self):
        """Определяет, нужно ли сжимать это сообщение"""
        # Не сжимаем сообщения пользователя
        if self.is_user:
            return False

        # Не сжимаем уже сжатые сообщения
        if self.content_compressed:
            return False

        # Не сжимаем отказы
        if self.content.startswith('[REFUSAL]'):
            return False

        # Не сжимаем первое AI сообщение в диалоге (уточняющие вопросы)
        first_ai_message = self.conversation.messages.filter(is_user=False).first()
        if first_ai_message and first_ai_message.id == self.id:
            LOGGER.debug(f'Сообщение {self.id} является первым AI сообщением - не сжимаем')
            return False

        return True

    def __str__(self):
        return f"{'User' if self.is_user else 'AI'}: {self.content[:50]}..."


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