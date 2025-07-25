import json
from django.shortcuts import render
from django.views import View
from django.views.decorators.http import require_POST
from django.db.models import Prefetch
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse
from django.utils.safestring import mark_safe
from django.utils.decorators import method_decorator
from .models import Conversation, Message, Feedback, Citation
from legal_ai.settings import LOGGER
from legal_ai.chat.services.llm_service import PerplexityService, QuestionValidator


@login_required
def chat_view(request):
    """Отображение страницы чата с историей диалогов"""
    user = request.user
    user_tariff = user.tariff

    tariff_query_limit = user_tariff.query_limit
    tariff_start_date = user.tariff_start_date
    tariff_expiration_date = user.tariff_expiration_date
    referrer_query_quantity = user.referrer_query_quantity
    auto_subscription = user.save_payment_method
    promo_code = user.promo_code
    referral_link = user.referral_link

    conversations = Conversation.objects.filter(user=user).order_by('-created_at')[:30]
    conversations_html = ""
    for conv in conversations:
        # Используем предзагруженное первое сообщение
        first_message = conv.messages.all().first()
        title = first_message.content[:50] if first_message else "Новый диалог"
        title = title.replace("[ANSWER]", "").replace("[REFUSAL]", "")
        # Собираем данные для JS
        messages_data = []
        for msg in conv.messages.all():
            messages_data.append({
                'role': 'User' if msg.is_user else 'Assistant',
                'content': msg.content
            })
        
        messages_json = mark_safe(json.dumps(messages_data))
        conv_data = {
            'messages_json': messages_data,
            'chatId': conv.pk,
        }
        conv_data_json = mark_safe(json.dumps(conv_data))
        conversations_html += f"""
            <div class="conversation-item"
                data-id="{conv.id}"
                onclick='loadConversation({conv.id})'>
                <div class="conversation-time">{conv.created_at.strftime('%Y-%m-%d')}</div>
                <div class="conversation-title">{title}</div>
            </div>
        """

    context = {
        'tariff_name': user_tariff.name,
        'tariff_query_limit': tariff_query_limit,
        'tariff_start_date': tariff_start_date,
        'tariff_expiration_date': tariff_expiration_date,
        'referrer_query_quantity': referrer_query_quantity,
        'base_query_quantity': user.base_query_quantity,
        'auto_subscription': auto_subscription,
        'promo_code': promo_code,
        'referral_link': referral_link,
        'conversations_html': conversations_html,
        'user_email': user.email
    }

    return render(request, 'chat/chat_2.html', context)

@login_required
@require_POST
def create_new_chat(request):
    LOGGER.debug(f'Request received: {request.body}')
    try:
        user = request.user
        conversation = Conversation.objects.create(user=user)
        return JsonResponse({'success': True, 'chat_id': conversation.id})
    except Exception as e:
        LOGGER.error(f'Error creating new chat: {str(e)}')
        return JsonResponse({'success': False}, status=500)


@login_required
@require_POST
def send_message(request):
    """Обработка отправки сообщения пользователя"""
    LOGGER.debug(f'send_message called with body: {request.body}')
    
    try:
        # 1. Валидация входных данных
        data = _validate_request_data(request)
        message_content = data['message_content']
        conversation_id = data.get('conversation_id')
        is_expert = data.get('is_expert', False)  # Извлекаем флаг экспертного режима

        # Проверяем лимиты запросов
        user = request.user
        base_query_limit = user.base_query_quantity
        referrer_query_quantity = user.referrer_query_quantity

        if base_query_limit > 0:
            base_query_limit -= 1
        elif referrer_query_quantity > 0:
            referrer_query_quantity -= 1
        else:
            return JsonResponse({'error': 'Request limit exceeded'}, status=400)

        # Обновляем лимиты запросов
        user.base_query_quantity = base_query_limit
        user.referrer_query_quantity = referrer_query_quantity
        user.save()

        # 2. Проверка существования диалога (если передан conversation_id)
        if conversation_id:
            try:
                conversation = Conversation.objects.get(id=conversation_id, user=request.user)
            except Conversation.DoesNotExist:
                return JsonResponse({'error': 'Conversation not found'}, status=404)
        else:
            conversation = None
        LOGGER.debug(conversation_id)
        
        # 3. Проверка тематики сообщения
        if not _is_message_relevant(message_content):
            return _create_refusal_response(conversation_id)
        
        # 4. Создание сообщения в БД (только для релевантных)
        if conversation:
            # Добавляем сообщение в существующий диалог
            conversation.create_message(content=message_content, is_user=True)
            user_messages_count = conversation.messages.filter(is_user=True).count()
            is_first_message = user_messages_count == 1
            LOGGER.debug("Не первое сообщение")
        else:
            # Создаем новый диалог с первым сообщением
            conversation = Conversation.objects.create(user=request.user, is_expert=is_expert)
            conversation.create_message(content=message_content, is_user=True)
            is_first_message = True
            LOGGER.debug("Первое сообщение")
        
        LOGGER.debug(f'Conversation {conversation.id}: first_message={is_first_message}, is_expert={is_expert}')
        
        # 5. Получение ответа от AI
        ai_response = _process_ai_response(
            message_content, 
            conversation, 
            is_first_message,
            is_expert
        )
        
        citations = ai_response.get('citations', [])
        # Получаем уникальные цитаты (без дублей)
        unique_citations = list(set(citations))

        # Создаём объекты Citation (пока не сохраняем в БД)
        citation_objs = [
            Citation(content=text.strip())
            for text in unique_citations
        ]

        # Массово сохраняем, игнорируя уже существующие (требуется Postgres/SQLite 3.24+)
        Citation.objects.bulk_create(
            citation_objs,
            ignore_conflicts=True,  # пропускаем существующие
        )

        # Теперь получаем все цитаты (и старые, и новые) одним запросом
        existing_citations = Citation.objects.filter(
            content__in=unique_citations
        )
        
        # 6. Сохранение ответа AI
        ai_message = conversation.create_message(
            content=ai_response['content'],
            is_user=False
        )

        if existing_citations:
            ai_message.citations.add(*existing_citations)

        return JsonResponse({
            'pk': ai_message.pk,
            'content': ai_response['content'],
            'conversation_id': conversation.id,
            'citations': _get_citations_for_response(ai_response, is_expert, is_first_message),
        })

    except ValueError as e:
        LOGGER.error(f'Validation error: {str(e)}')
        return JsonResponse({'error': str(e)}, status=400)
    except Exception as e:
        LOGGER.error(f'Unexpected error: {str(e)}')
        return JsonResponse({'error': 'Internal server error'}, status=500)


def _get_citations_for_response(ai_response, is_expert, is_first_message):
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

def _validate_request_data(request):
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

def _is_message_relevant(message_content):
    """Проверка соответствия сообщения тематике сервиса"""
    LOGGER.debug('Validating message topic')
    validation_result = QuestionValidator.validate_question(message_content)
    return validation_result.get('should_answer', True)


def _create_refusal_response(conversation_id):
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


def _process_ai_response(message_content, conversation, is_first_message, is_expert):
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


def _schedule_compression_if_needed(ai_message, is_first_message):
    """Планирование асинхронного сжатия сообщения если необходимо"""
    # Используем метод модели для проверки необходимости сжатия
    if ai_message.should_compress():
        from legal_ai.tasks import compress_ai_message
        compress_ai_message.delay(ai_message.id)
        LOGGER.debug(f'Scheduling compression for message {ai_message.id}')
    else:
        LOGGER.debug(f'Skipping compression for message {ai_message.id}')


@login_required
def get_conversation_history(request, conversation_id):
    """Получение истории сообщений диалога"""
    try:
        conversation = Conversation.objects.get(id=conversation_id, user=request.user)
        messages = conversation.messages.prefetch_related(
            Prefetch('citations', queryset=Citation.objects.only('content'))
        ).all().order_by('created_at')
        data = []
        for message in messages:

            data.append({
                'pk': message.pk,
                'content': message.content,
                'is_user': message.is_user,
                'created_at': message.created_at,
                'citations': [
                    citation.content for citation in message.citations.all()
                ]
            })

        # LOGGER.debug(f'Fetched messages for conversation {conversation_id}: {data}')
        return JsonResponse({
            'messages': data
        })
    except Conversation.DoesNotExist:
        return JsonResponse({'error': 'Conversation not found'}, status=404)


@method_decorator(login_required, name='dispatch')
@method_decorator(require_http_methods(["POST"]), name='dispatch')
class SaveUsersFeedbackView(View):

    def post(self, request, *args, **kwargs):

        try:
            data = json.loads(request.body)
            message_id = data.get('message_id')
            rating = data.get('rating')
            comment = data.get('comment', '')
        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Неверный формат данных'}, status=400)

        if not message_id or rating not in ['good', 'bad']:
            return JsonResponse({'status': 'error', 'message': 'Пожалуйста, заполните поля рейтинга и сообщения'}, status=400)

        try:
            message = Message.objects.get(id=message_id)
        except Message.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Сообщение не найдено'}, status=404)

        # Сохранение отзыва
        Feedback.objects.create(
            message=message,
            rating=rating,
            comment=comment,
        )

        return JsonResponse({'status': 'success', 'message': 'Отзыв успешно отправлен'})
