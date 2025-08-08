import json
from django.shortcuts import render
from django.views import View
from django.views.decorators.http import require_POST, require_http_methods
from django.db.models import Prefetch
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils.safestring import mark_safe
from django.utils.decorators import method_decorator
from .models import Conversation, Message, Feedback, Citation
from .services.chat_service import ChatService
from legal_ai.settings import LOGGER
from legal_ai.chat.services.llm_service import (
    PerplexityService, 
    QuestionValidator, 
    ExpertAnalysisService,
    get_processing_mode
)


@login_required
def chat_view(request):
    """Отображение страницы чата с историей диалогов"""
    user = request.user
    user_tariff = user.tariff

    # Оптимизированный запрос диалогов с prefetch первого сообщения
    conversations = Conversation.objects.filter(user=user).prefetch_related(
        Prefetch(
            'messages',
            queryset=Message.objects.filter(is_user=True).order_by('created_at')[:1],
            to_attr='first_user_message'
        )
    ).order_by('-created_at')[:30]

    # Генерация HTML для диалогов
    conversations_html = _build_conversations_html(conversations)

    context = {
        'tariff_name': user_tariff.name,
        'tariff_query_limit': user_tariff.query_limit,
        'tariff_start_date': user.tariff_start_date,
        'tariff_expiration_date': user.tariff_expiration_date,
        'referrer_query_quantity': user.referrer_query_quantity,
        'base_query_quantity': user.base_query_quantity,
        'auto_subscription': user.save_payment_method,
        'promo_code': user.promo_code,
        'referral_link': user.referral_link,
        'conversations_html': conversations_html,
        'user_email': user.email
    }

    return render(request, 'chat/chat_2.html', context)


@login_required
@require_POST
def send_message(request):
    """Основной обработчик отправки сообщений с поддержкой экспертного режима"""
    try:
        # 1. Парсинг и валидация запроса
        request_data = _parse_and_validate_request(request)
        
        # 2. Проверка лимитов пользователя
        if not _check_and_update_user_limits(request.user):
            return JsonResponse({'error': 'Request limit exceeded'}, status=400)
        
        # 3. Валидация тематики вопроса
        if not _validate_message_relevance(request_data['message_content']):
            return _create_refusal_response(request_data.get('conversation_id'))
        
        # 4. Получение или создание диалога
        conversation = _get_or_create_conversation(
            request.user, 
            request_data.get('conversation_id'), 
            request_data['is_expert']
        )
        
        # 5. Сохранение сообщения пользователя
        conversation.create_message(content=request_data['message_content'], is_user=True)
        
        # 6. Определение режима обработки
        processing_mode = get_processing_mode(request_data['is_expert'], conversation)
        LOGGER.info(f"Conversation {conversation.id}: {processing_mode['mode_description']}")
        
        # 7. Обработка сообщения согласно режиму
        ai_response = _process_message_by_mode(
            message_content=request_data['message_content'],
            conversation=conversation,
            processing_mode=processing_mode
        )
        
        # 8. Сохранение ответа AI и цитат
        ai_message = _save_ai_response(conversation, ai_response)
        
        # 9. Планирование асинхронного сжатия
        _schedule_compression_if_needed(ai_message, processing_mode['is_first_message'])
        
        # 10. Формирование ответа
        return JsonResponse({
            'pk': ai_message.pk,
            'content': ai_response['content'],
            'conversation_id': conversation.id,
            'citations': _get_citations_for_response(ai_response, request_data['is_expert'], processing_mode['is_first_message']),
        })

    except ValidationError as e:
        LOGGER.warning(f'Validation error: {str(e)}')
        return JsonResponse({'error': str(e)}, status=400)
    except ProcessingError as e:
        LOGGER.error(f'Processing error: {str(e)}')
        return JsonResponse({'error': 'Экспертный анализ временно недоступен. Попробуйте позже.'}, status=500)
    except Exception as e:
        LOGGER.error(f'Unexpected error: {str(e)}')
        return JsonResponse({'error': 'Internal server error'}, status=500)


@login_required
def get_conversation_history(request, conversation_id):
    """Получение истории сообщений диалога с информацией о режиме"""
    try:
        conversation = Conversation.objects.get(id=conversation_id, user=request.user)
        
        # Оптимизированный запрос сообщений с цитатами
        messages = conversation.messages.prefetch_related(
            Prefetch('citations', queryset=Citation.objects.only('content'))
        ).order_by('created_at')
        
        messages_data = [
            {
                'pk': message.pk,
                'content': message.content,
                'is_user': message.is_user,
                'created_at': message.created_at,
                'citations': [citation.content for citation in message.citations.all()]
            }
            for message in messages
        ]

        return JsonResponse({
            'messages': messages_data,
            'is_expert': conversation.is_expert
        })
        
    except Conversation.DoesNotExist:
        return JsonResponse({'error': 'Conversation not found'}, status=404)


@method_decorator(login_required, name='dispatch')
@method_decorator(require_http_methods(["POST"]), name='dispatch')
class SaveUsersFeedbackView(View):
    """Обработка пользовательской обратной связи"""

    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
            message_id = data.get('message_id')
            rating = data.get('rating')
            comment = data.get('comment', '')
            
        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Неверный формат данных'}, status=400)

        if not message_id or rating not in ['good', 'bad']:
            return JsonResponse({'status': 'error', 'message': 'Некорректные данные рейтинга'}, status=400)

        try:
            message = Message.objects.get(id=message_id)
            Feedback.objects.create(message=message, rating=rating, comment=comment)
            return JsonResponse({'status': 'success', 'message': 'Отзыв успешно отправлен'})
            
        except Message.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Сообщение не найдено'}, status=404)


# =============================================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# =============================================================================

def _parse_and_validate_request(request):
    """Парсинг и валидация входящего запроса"""
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        raise ValidationError('Invalid JSON format')
    
    messages = data.get('messages', [])
    if not messages or not messages[-1].get('content'):
        raise ValidationError('Message content is required')
    
    return {
        'message_content': messages[-1].get('content').strip(),
        'conversation_id': data.get('conversation_id'),
        'is_expert': data.get('is_expert', False)
    }


def _check_and_update_user_limits(user):
    """Проверка и обновление лимитов пользователя"""
    if user.base_query_quantity > 0:
        user.base_query_quantity -= 1
        user.save(update_fields=['base_query_quantity'])
        return True
    elif user.referrer_query_quantity > 0:
        user.referrer_query_quantity -= 1
        user.save(update_fields=['referrer_query_quantity'])
        return True
    return False


def _validate_message_relevance(message_content):
    """Проверка соответствия сообщения тематике сервиса"""
    try:
        validation_result = QuestionValidator.validate_question(message_content)
        return validation_result.get('should_answer', True)
    except Exception as e:
        LOGGER.warning(f'Message validation failed: {str(e)}')
        return True  # В случае ошибки валидации разрешаем обработку


def _get_or_create_conversation(user, conversation_id, is_expert):
    """Получение существующего или создание нового диалога"""
    if conversation_id:
        try:
            conversation = Conversation.objects.get(id=conversation_id, user=user)
            LOGGER.debug(f"Loaded existing conversation {conversation_id}")
            return conversation
        except Conversation.DoesNotExist:
            raise ValidationError('Conversation not found')
    else:
        conversation = Conversation.objects.create(user=user, is_expert=is_expert)
        LOGGER.debug(f"Created new conversation {conversation.id}, expert_mode={is_expert}")
        return conversation


def _process_message_by_mode(message_content, conversation, processing_mode):
    """Обработка сообщения в зависимости от выбранного режима"""
    
    if processing_mode['use_expert_analysis']:
        # Двухэтапная обработка: Perplexity → GPT
        LOGGER.debug("Using two-stage processing: Perplexity → GPT")
        
        # Этап 1: Поиск через Perplexity
        search_results = PerplexityService.make_request(
            message_content,
            conversation=conversation,
            is_first_message=processing_mode['is_first_message'],
            is_expert=True
        )
        
        # Этап 2: Экспертный анализ через GPT
        try:
            expert_response = ExpertAnalysisService.analyze_with_context(
                user_message=message_content,
                search_results=search_results,
                conversation=conversation
            )
            return expert_response
            
        except Exception as e:
            # В случае ошибки GPT возвращаем результат поиска
            LOGGER.error(f"Expert analysis failed, falling back to search results: {str(e)}")
            raise ProcessingError(f"Expert analysis unavailable: {str(e)}")
    
    else:
        # Обычная обработка через Perplexity
        LOGGER.debug("Using standard processing: Perplexity only")
        
        # Определяем нужно ли передавать флаг экспертного режима
        # (для первого сообщения в экспертном режиме нужен is_expert=True)
        is_expert_mode = conversation.is_expert if conversation else False
        
        return PerplexityService.make_request(
            message_content,
            conversation=conversation if not processing_mode['is_first_message'] else None,
            is_first_message=processing_mode['is_first_message'],
            is_expert=is_expert_mode
        )


def _save_ai_response(conversation, ai_response):
    """Сохранение ответа AI и связанных цитат"""
    # Создание сообщения AI
    ai_message = conversation.create_message(
        content=ai_response['content'],
        is_user=False
    )
    
    # Обработка цитат
    citations = ai_response.get('citations', [])
    if citations:
        unique_citations = list(set(citations))
        
        # Создание объектов Citation
        citation_objs = [Citation(content=text.strip()) for text in unique_citations]
        Citation.objects.bulk_create(citation_objs, ignore_conflicts=True)
        
        # Связывание с сообщением
        existing_citations = Citation.objects.filter(content__in=unique_citations)
        ai_message.citations.add(*existing_citations)
    
    return ai_message


def _schedule_compression_if_needed(ai_message, is_first_message):
    """Планирование асинхронного сжатия сообщения"""
    if ai_message.should_compress():
        from legal_ai.tasks import compress_ai_message
        compress_ai_message.delay(ai_message.id)
        LOGGER.debug(f'Scheduled compression for message {ai_message.id}')


def _get_citations_for_response(ai_response, is_expert, is_first_message):
    """Определение цитат для отправки клиенту"""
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


def _create_refusal_response(conversation_id):
    """Создание ответа с отказом при нерелевантном вопросе"""
    refusal_message = (
        "Извините, я специализируюсь только на юридических и административных "
        "вопросах граждан РФ. Этот вопрос выходит за рамки моей экспертизы."
    )
    
    return JsonResponse({
        'content': refusal_message,
        'conversation_id': conversation_id,
        'citations': []
    })


def _build_conversations_html(conversations):
    """Генерация HTML для списка диалогов"""
    conversations_html = ""
    for conv in conversations:
        first_message = conv.first_user_message[0] if conv.first_user_message else None
        title = first_message.content[:50] if first_message else "Новый диалог"
        title = title.replace("[ANSWER]", "").replace("[REFUSAL]", "")
        
        conversations_html += f"""
            <div class="conversation-item"
                data-id="{conv.id}"
                onclick='loadConversation({conv.id})'>
                <div class="conversation-time">{conv.created_at.strftime('%Y-%m-%d')}</div>
                <div class="conversation-title">{title}</div>
            </div>
        """
    return conversations_html


class ValidationError(Exception):
    """Исключение для ошибок валидации входных данных"""
    pass


class ProcessingError(Exception):
    """Исключение для ошибок обработки сообщений"""
    pass