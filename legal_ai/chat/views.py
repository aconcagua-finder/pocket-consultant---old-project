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
        user = request.user
        conversation = Conversation.objects.create(user=user)
        return JsonResponse({'success': True, 'chat_id': conversation.id})
    except Exception as e:
        LOGGER.error(f'Error creating new chat: {str(e)}')
        return JsonResponse({'success': False}, status=500)

@login_required
@require_POST
def send_message(request):

    try:
        data = json.loads(request.body)
        LOGGER.debug(f'Request received: {request.body}')
        chat_id = data.get('chat_id')
        message_text = data.get('messages')

        if not message_text:
            return JsonResponse({'error': 'message are required'}, status=400)

        user = request.user

        # Получаем или создаем диалог
        if not chat_id:
            conversation = Conversation.objects.create(user=user)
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
            ai_response = PerplexityService.make_request(message_text)
        except Exception as e:
            LOGGER.error(f'Error in PerplexityService: {str(e)}')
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

        return JsonResponse({
            'success': True,
            'message': user_message.content,
            'message_id': user_message.pk,
            'citations': citations,
            'assistant_message': assistant_message.content
        })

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
