from celery import shared_task
from legal_ai.settings import LOGGER
from .models import Message
from .services.llm_service import LLMService

@shared_task
def compress_ai_message(message_id):
    """
    Асинхронная задача для сжатия AI сообщения
    
    Args:
        message_id: ID сообщения для сжатия
    """
    try:
        # Получаем сообщение
        message = Message.objects.get(pk=message_id)
        
        # Проверяем что это AI сообщение и оно еще не сжато
        if message.is_user:
            LOGGER.debug(f"Message {message_id} is user message, skipping compression")
            return
            
        if message.content_compressed:
            LOGGER.debug(f"Message {message_id} already compressed, skipping")
            return
            
        # Пропускаем отказы и первые сообщения
        if '[REFUSAL]' in message.content:
            LOGGER.debug(f"Message {message_id} is refusal, skipping compression")
            return
            
        # Проверяем что это не первое AI сообщение в диалоге
        conversation = message.conversation
        ai_messages_count = conversation.messages.filter(is_user=False).count()
        if ai_messages_count <= 1:
            LOGGER.debug(f"Message {message_id} is first AI message, skipping compression")
            return
        
        # Сжимаем сообщение
        LOGGER.info(f"Starting compression for message {message_id}")
        compressed_text = LLMService.compress_message(message.content)
        
        # Сохраняем сжатую версию
        message.content_compressed = compressed_text
        message.save()
        
        original_len = len(message.content)
        compressed_len = len(compressed_text)
        compression_ratio = (1 - compressed_len / original_len) * 100
        
        LOGGER.info(f"Message {message_id} compressed successfully. "
                   f"Original: {original_len} chars, Compressed: {compressed_len} chars, "
                   f"Ratio: {compression_ratio:.1f}%")
        
    except Message.DoesNotExist:
        LOGGER.error(f"Message {message_id} not found")
    except Exception as e:
        LOGGER.error(f"Error compressing message {message_id}: {str(e)}", exc_info=True)