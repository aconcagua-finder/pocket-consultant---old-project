import json
from django.http import JsonResponse
from legal_ai.chat.services.llm_service import PerplexityService, QuestionValidator
from legal_ai.settings import LOGGER


class ChatService:

    @staticmethod
    def get_citations_for_response(ai_response, is_expert, is_first_message):
        """
        Определяет какие цитаты возвращать клиенту в зависимости от режима и этапа диалога
        """
        citations = ai_response.get('citations', [])

        if not citations:
            return []

        if not is_expert:
            LOGGER.debug('Citations: обычный режим - возвращаем все цитаты')
            return citations

        elif is_first_message:
            LOGGER.debug('Citations: экспертный режим, первое сообщение - скрываем цитаты')
            return []

        else:
            LOGGER.debug('Citations: экспертный режим, продолжение - возвращаем цитаты')
            return citations

    @staticmethod
    def validate_request_data(request):
        """Валидация входных данных запроса"""
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            raise ValueError('Invalid JSON format')

        messages = data.get('messages', [])
        if not messages or not messages[-1].get('content'):
            raise ValueError('Message is required')

        return {
            'message_content': messages[-1].get('content'),
            'conversation_id': data.get('conversation_id'),
            'is_expert': data.get('is_expert', False)  # Добавляем извлечение флага
        }

    @staticmethod
    def is_message_relevant(message_content):
        """Проверка соответствия сообщения тематике сервиса"""
        LOGGER.debug('Validating message topic')
        validation_result = QuestionValidator.validate_question(message_content)
        return validation_result.get('should_answer', True)


    @staticmethod
    def create_refusal_response(conversation_id):
        """Создание ответа с отказом (без сохранения в БД)"""
        refusal_message = (
            "Извините, я специализируюсь только на юридических и административных "
            "вопросах граждан РФ. Этот вопрос выходит за рамки моей экспертизы."
        )

        return JsonResponse({
            'content': refusal_message,
            'conversation_id': conversation_id if conversation_id else None,
            'citations': []
        })


    @staticmethod
    def process_ai_response(message_content, conversation, is_first_message, is_expert):
        """Получение ответа от AI через Perplexity"""
        LOGGER.debug(f'Sending request to PerplexityService (first_message={is_first_message}, is_expert={is_expert})')

        try:
            # Передаем флаг экспертного режима в PerplexityService
            ai_response = PerplexityService.make_request(
                message_content,
                conversation=conversation if not is_first_message else None,
                is_first_message=is_first_message,
                is_expert=is_expert
            )

            LOGGER.debug(f'Used mode: {"EXPERT" if is_expert else "NORMAL"}, first_message={is_first_message}')
            return ai_response

        except Exception as e:
            LOGGER.error(f'Error in PerplexityService: {str(e)}')
            raise

    @staticmethod
    def schedule_compression_if_needed(ai_message, is_first_message):
        """Планирование асинхронного сжатия сообщения если необходимо"""
        # Используем метод модели для проверки необходимости сжатия
        if ai_message.should_compress():
            from legal_ai.tasks import compress_ai_message
            compress_ai_message.delay(ai_message.id)
            LOGGER.debug(f'Scheduling compression for message {ai_message.id}')
        else:
            LOGGER.debug(f'Skipping compression for message {ai_message.id}')
