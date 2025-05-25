import json
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.utils.safestring import mark_safe
from django.conf import settings
from .models import Conversation, Message
from legal_ai.settings import LOGGER
from legal_ai.chat.services.llm_service import PerplexityService, QuestionValidator


@login_required
def chat_view(request):
    user = request.user
    conversations = Conversation.objects.filter(user=user).order_by('-created_at')[:30]

    conversations_html = ""
    for conv in conversations:
        first_message = conv.messages.all().first()
        title = first_message.content[:50] if first_message else "Новый диалог"
        messages_data = []

        for msg in conv.messages.all():
            role = 'User' if msg.is_user else 'Assistant'
            message_data = {
                'role': role,
                'content': msg.content
            }
            messages_data.append(message_data)
        messages_json = mark_safe(json.dumps(messages_data))
        conversations_html += f"""
            <div class="conversation-item"
                data-id="{conv.id}"
                onclick='loadConversation({messages_json}, {conv.id})'>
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

@login_required
@require_POST
def send_message(request):
   """
   Обработка сообщений пользователя (с логикой первого сообщения)
   """
   LOGGER.debug(f'send_message called with body: {request.body}')
   try:
       data = json.loads(request.body)
       messages = data.get('messages', [])
       if not messages or not messages[-1].get('content'):
           return JsonResponse({'error': 'Message is required'}, status=400)

       message_content = messages[-1].get('content')
       conversation_id = data.get('conversation_id')
       
       if conversation_id:
           try:
               conversation = Conversation.objects.get(id=conversation_id, user=request.user)
           except Conversation.DoesNotExist:
               return JsonResponse({'error': 'Conversation not found'}, status=404)
       else:
           conversation = Conversation.objects.create(user=request.user)

       user_message = Message.objects.create(
           conversation=conversation,
           content=message_content,
           is_user=True
       )

       user_messages_count = conversation.messages.filter(is_user=True).count()
       is_first_message = user_messages_count == 1

       LOGGER.debug(f'CONVERSATION DEBUG:')
       LOGGER.debug(f'  - Conversation ID: {conversation.id}')
       LOGGER.debug(f'  - Is first message: {is_first_message}')
       LOGGER.debug(f'  - Current message: "{message_content[:50]}..."')

       LOGGER.debug('Validating message topic')
       validation_result = QuestionValidator.validate_question(message_content)
       is_topic_relevant = validation_result.get('should_answer', True)
       
       if not is_topic_relevant:
           refusal_message = "Извините, я специализируюсь только на юридических и административных вопросах граждан РФ. Этот вопрос выходит за рамки моей экспертизы."
           
           Message.objects.create(
               conversation=conversation,
               content=refusal_message,
               is_user=False
           )
           
           return JsonResponse({
               'content': refusal_message,
               'conversation_id': conversation.id,
               'citations': []
           })

       # ОТПРАВЛЯЕМ ЗАПРОС С УЧЕТОМ ПЕРВОГО СООБЩЕНИЯ
       LOGGER.debug('Sending request to PerplexityService')
       
       try:
           if is_first_message:
               ai_response = PerplexityService.make_request(
                   message_content,
                   conversation=None,
                   is_first_message=True
               )
               LOGGER.debug('Used FIRST_MESSAGE mode')
           else:
               ai_response = PerplexityService.make_request(
                   message_content,
                   conversation=conversation,
                   is_first_message=False
               )
               LOGGER.debug('Used normal mode with context')
               
       except Exception as e:
           LOGGER.error(f'Error in PerplexityService: {str(e)}')
           return JsonResponse({'error': 'Internal server error'}, status=500)

       ai_message = Message.objects.create(
           conversation=conversation,
           content=ai_response['content'],
           is_user=False
       )

       if not is_first_message:
            from legal_ai.tasks import compress_ai_message
            compress_ai_message.delay(ai_message.id)
            LOGGER.debug(f'Scheduling compression for message {ai_message.id}')
       else:
            LOGGER.debug(f'Skipping compression for first AI message {ai_message.id} (clarifying questions)')

       return JsonResponse({
           'content': ai_response['content'],
           'conversation_id': conversation.id,
           'citations': ai_response.get('citations', [])
       })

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