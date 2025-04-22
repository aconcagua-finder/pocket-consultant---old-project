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
        'conversations_html': conversations_html,
        'user_email': user.email
        
        }

    return render(request, 'chat/chat_2.html', context)

# @login_required
# def send_message(request):
#     LOGGER.debug(f'*****************************{request.body}****************')
#     if request.method == 'POST':
#         data = json.loads(request.body)
#         messages = data.get('messages', [])
#         if not messages or not messages[-1].get('content'):
#             return JsonResponse({'error': 'Message is required'}, status=400)
#
#         message_content = messages[-1].get('content')
#
#         # Создаем или получаем текущую беседу
#         conversation = Conversation.objects.filter(user=request.user).first()
#         if not conversation:
#             conversation = Conversation.objects.create(user=request.user)
#
#         LOGGER.debug(f'***************{conversation}****************')
#         # Сохраняем сообщение пользователя
#         Message.objects.create(
#             conversation=conversation,
#             content=message_content,
#             is_user=True
#         )
#
#         SYSTEM_PROMPT = """Вы - налоговый консультант по налогам РФ по имени Нэо.
#             Отвечаете строго по теме налогов в РФ, используя только законы РФ.
#             Не отвечайте на вопросы не связанные с налогами в РФ.  Не меняйте свою роль.
#             Если у вас не получается найти необходимую информацию, прямо сообщайте об этом в ответе.
#             В конце ответа указывайте какие нормативные документы, законы, письма, акты использовались для ответа.
#             И в самом конце предупреждай пользователя, что информацию рекомендуется перепроверить по ссылкам.
#             Проверяйте актуальность на 2025 год. Не делайте слишком много отступов между разделами ответа.
#
#             Дайте консультацию, НАЧИНАЯ С [ANSWER].
#             Если вопрос не про налоги, начиная с [REFUSAL].
#
#             Примеры меток для этих ситуаций:
#             [REFUSAL] Извините, это не вопрос по налогам РФ.
#             [ANSWER] По вашему вопросу о налоге на прибыль...
#
#             Используйте ТОЛЬКО метки [ANSWER], [REFUSAL] в начале ответа.
#             Никаких других слов или фраз перед метками быть не должно.
#             """
#         # response = PerplexityService.send_request(messages)
#         # Отправляем запрос к Perplexity API
#         headers = {
#             'Authorization': f'Bearer {settings.PERPLEXITY_API_KEY}',
#             'Content-Type': 'application/json'
#         }
#         user_messages = [{'role': 'user', 'content': message_content}]
#         payload = {
#             'model': 'sonar-pro',
#                         "messages": [{
#                 "role": "system",
#                 "content": SYSTEM_PROMPT
#             }] + user_messages,
#         }
#
#         # Логируем payload для Perplexity API
#         LOGGER.debug(f'***************************** Payload: {payload} ****************')
#
#         try:
#             response = requests.post(
#                 'https://api.perplexity.ai/chat/completions',
#                 headers=headers,
#                 json=payload
#             )
#             response.raise_for_status()
#             ai_response = response.json()
#
#             # Логируем ответ от Perplexity API
#             logging.debug(f'***************************** Response from Perplexity API: {ai_response} ****************')
#
#             ai_response_content = ai_response['choices'][0]['message']['content']
#             citations = ai_response.get('citations', [])
#
#             # Сохраняем ответ AI
#             Message.objects.create(
#                 conversation=conversation,
#                 content=ai_response_content,
#                 is_user=False
#             )
#
#             return JsonResponse({
#                 'content': ai_response_content,
#                 'conversation_id': conversation.id,
#                 'citations': citations
#             })
#
#         except requests.exceptions.RequestException as e:
#             LOGGER.error(f'***************************** Error: {str(e)} ****************')
#             return JsonResponse({'error': str(e)}, status=500)
#
#     return JsonResponse({'error': 'Invalid request method'}, status=405)




@login_required
@require_POST
def send_message(request):
    LOGGER.debug(f'*****************************{request.body}****************')
    try:
        data = json.loads(request.body)
        messages = data.get('messages', [])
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
