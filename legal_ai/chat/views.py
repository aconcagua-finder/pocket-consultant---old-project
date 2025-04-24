import json
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.utils.safestring import mark_safe
from django.conf import settings
from .models import Conversation, Message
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
        title = first_message.content[:50]
        messages_data = []

        for msg in conv.messages.all():
            role = 'User' if msg.is_user else 'Asisstant'
            message_data = {
                'role': role,
                'content': msg.content
            }
            messages_data.append(message_data)
        messages_json = mark_safe(json.dumps(messages_data))
        conversations_html += f"""
        <div class="conversation-item" onclick='loadConversation({messages_json})'>
            <div class="conversation-time">{conv.created_at.strftime('%Y-%m-%d')}</div>
            <div class="conversation-title">{title}</div>
        </div>
        """
    LOGGER.debug(f'***************{conversations}****************')

    context = {
        'tariff_name': user_tariff.name,
        'tariff_query_limit': tariff_query_limit,
        'tariff_start_date': tariff_start_date,
        'tariff_expiration_date':tariff_expiration_date,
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
def send_message(request):
    LOGGER.debug(f'*****************************{request.body}****************')
    try:
        data = json.loads(request.body)
        messages = data.get('messages', [])
        user = request.user
        user_tariff = user.tariff

        tariff_query_limit = user_tariff.query_limit
        tariff_start_date = user_tariff.start_date
        tariff_expiration_date = user_tariff.expiration_date
        referrer_query_quantity = user.referrer_query_quantity
        auto_subscription = user.save_payment_method


        if not messages or not messages[-1].get('content'):
            return JsonResponse({'error': 'Message is required'}, status=400)

        message_content = messages[-1].get('content')

        # Создаем или получаем текущую беседу
        conversation = Conversation.objects.filter(user=request.user).first()
        if not conversation:
            conversation = Conversation.objects.create(user=request.user)

        LOGGER.debug(f'***************{conversation}****************')

        # Сохраняем сообщение пользователя
        Message.objects.create(
            conversation=conversation,
            content=message_content,
            is_user=True
        )

        # Отправляем запрос к Perplexity API через сервис
        try:
            ai_response = PerplexityService.make_request(message_content)
        except Exception as e:
            LOGGER.error(f'Error in PerplexityService: {str(e)}')
            return JsonResponse({'error': 'Internal server error'}, status=500)

        # Сохраняем ответ AI
        Message.objects.create(
            conversation=conversation,
            content=ai_response['content'],
            is_user=False
        )

        return JsonResponse({
            'content': ai_response['content'],
            'conversation_id': conversation.id,
            'citations': ai_response['citations']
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
        messages = conversation.messages.all()
        return JsonResponse({
            'messages': list(messages.values('content', 'is_user', 'created_at'))
        })
    except Conversation.DoesNotExist:
        return JsonResponse({'error': 'Conversation not found'}, status=404)
