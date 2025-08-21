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
from django.conf import settings
from .models import Conversation, Message, Feedback, Citation
from legal_ai.settings import LOGGER
from legal_ai.chat.services.llm_service import PerplexityService

@login_required
def chat_view(request):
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
        first_message = conv.messages.all().first()

        title = first_message.content[:50] if first_message else "Новый диалог"
        title = title.replace("[ANSWER]", "").replace("[REFUSAL]", "")
        messages_data = []

        for msg in conv.messages.all():
            role = 'User' if msg.is_user else 'Assistant'
            message_data = {
                'role': role,
                'content': msg.content
            }
            messages_data.append(message_data)
        messages_json = mark_safe(json.dumps(messages_data))
        conv_data = {
            'messages_json': messages_data,
            'chatId': conv.pk,
        }
        conv_data_json = mark_safe(json.dumps(conv_data))
        conversations_html += f"""
        <div id="{conv.pk}" class="conversation-item" onclick='loadConversation({conv.pk})'>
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
        data = json.loads(request.body) if request.body else {}
        user = request.user
        is_expert = data.get('is_expert', False)
        conversation = Conversation.objects.create(user=user, is_expert=is_expert)
        return JsonResponse({'success': True, 'chat_id': conversation.id})
    except Exception as e:
        LOGGER.error(f'Error creating new chat: {str(e)}')
        return JsonResponse({'success': False}, status=500)

@login_required
@require_POST
def send_message(request):
    LOGGER.debug(f'=== START send_message ===')
    LOGGER.debug(f'User authenticated: {request.user.is_authenticated}')
    LOGGER.debug(f'User: {request.user.email if request.user.is_authenticated else "Anonymous"}')
    
    try:
        data = json.loads(request.body)
        LOGGER.debug(f'Request received: {request.body}')
        LOGGER.debug(f'Parsed data: {data}')
        chat_id = data.get('conversation_id')  # Изменено с chat_id на conversation_id
        message_text = data.get('messages')

        if not message_text:
            return JsonResponse({'error': 'message are required'}, status=400)

        user = request.user

        # Получаем или создаем диалог
        if not chat_id:
            is_expert = data.get('is_expert', False)
            conversation = Conversation.objects.create(user=user, is_expert=is_expert)
        else:
            conversation = Conversation.objects.filter(id=chat_id, user=user).first()

        # Сохраняем сообщение пользователя
        user_message = Message.objects.create(
            conversation=conversation,
            content=message_text[0].get('content'),
            is_user=True
        )
        # Проверяем лимиты запросов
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

        # Отправляем запрос к Perplexity API через сервис
        try:
            # Получаем флаг is_expert из conversation
            is_expert_mode = conversation.is_expert if conversation else False
            LOGGER.debug(f'Calling PerplexityService with message_text: {message_text}, is_expert: {is_expert_mode}')
            ai_response = PerplexityService.make_request(message_text, is_expert=is_expert_mode)
            LOGGER.debug(f'PerplexityService returned: {ai_response}')
            
            if not ai_response or 'content' not in ai_response:
                LOGGER.error(f'Invalid response from PerplexityService: {ai_response}')
                return JsonResponse({'error': 'Invalid response from AI service'}, status=500)
                
        except Exception as e:
            LOGGER.error(f'Error in PerplexityService: {str(e)}', exc_info=True)
            return JsonResponse({'error': 'Internal server error'}, status=500)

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

        assistant_message_content = ai_response['content']
        # Сохраняем ответ AI
        assistant_message = Message.objects.create(
            conversation=conversation,
            content=assistant_message_content,
            is_user=False
        )
        if existing_citations:
            assistant_message.citations.add(*existing_citations)

        response_data = {
            'success': True,
            'message': user_message.content,
            'message_id': user_message.pk,
            'assistant_message_id': assistant_message.pk,  # ID сообщения ассистента для feedback
            'citations': citations,
            'assistant_message': assistant_message.content,
            'content': assistant_message.content,  # Добавляем для совместимости с фронтендом
            'conversation_id': conversation.id  # Добавляем conversation_id
        }
        
        LOGGER.debug(f'=== SENDING RESPONSE TO CLIENT ===')
        LOGGER.debug(f'Response data: {response_data}')
        LOGGER.debug(f'=== END send_message ===')
        
        return JsonResponse(response_data)

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        LOGGER.error(f'Unexpected error: {str(e)}')
        return JsonResponse({'error': 'Internal server error'}, status=500)

@login_required
def get_conversation_history(request, conversation_id):
    try:
        conversation = Conversation.objects.get(id=conversation_id, user=request.user)
        #messages = conversation.messages.all()
        messages = conversation.messages.prefetch_related(
            Prefetch('citations', queryset=Citation.objects.only('content'))
        ).all().order_by('created_at')
        data = []
        #data = list(messages.values('pk', 'content', 'is_user', 'created_at'))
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

        LOGGER.debug(f'Fetched messages for conversation {conversation_id}: {data}')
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
            <div class="conversation-item" data-id="{conv.id}">
                <div class="conversation-content" onclick='loadConversation({conv.id})'>
                    <div class="conversation-title">{title}</div>
                </div>
                <div class="conversation-menu-trigger" onclick="event.stopPropagation(); showConversationMenu(event, {conv.id})">
                    <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                        <circle cx="8" cy="3" r="1.5" fill="currentColor"/>
                        <circle cx="8" cy="8" r="1.5" fill="currentColor"/>
                        <circle cx="8" cy="13" r="1.5" fill="currentColor"/>
                    </svg>
                </div>
            </div>
        """
    return conversations_html


class ValidationError(Exception):
    """Исключение для ошибок валидации входных данных"""
    pass


class ProcessingError(Exception):
    """Исключение для ошибок обработки сообщений"""
    pass


@login_required
def test_markdown_view(request):
    """Тестовая страница для проверки markdown рендеринга"""
    return render(request, 'chat/test_markdown.html')
