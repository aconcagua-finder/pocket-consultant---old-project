import json
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.utils.safestring import mark_safe
from django.conf import settings
from .models import Conversation, Message
from legal_ai.settings import LOGGER
from legal_ai.chat.services.llm_service import PerplexityService, QuestionValidator, ClarificationGenerator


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


@login_required
@require_POST
def send_message(request):
    """
    Обработка сообщений пользователя с этапами:
    1. Валидация вопроса (тематика налогов, ясность вопроса)
    2. Генерация уточняющих вопросов при необходимости (clarity_confidence < 85%)
    3. Отправка запроса в Perplexity API
    """
    LOGGER.debug(f'*****************************{request.body}****************')
    try:
        data = json.loads(request.body)
        messages = data.get('messages', [])
        if not messages or not messages[-1].get('content'):
            return JsonResponse({'error': 'Message is required'}, status=400)

        message_content = messages[-1].get('content')
        conversation_id = data.get('conversation_id')
        clarification_response = data.get('clarification_response', False)
        
        # Получаем или создаем беседу
        if conversation_id:
            try:
                conversation = Conversation.objects.get(id=conversation_id, user=request.user)
            except Conversation.DoesNotExist:
                return JsonResponse({'error': 'Conversation not found'}, status=404)
        else:
            conversation = Conversation.objects.create(user=request.user)

        # Сохраняем сообщение пользователя
        Message.objects.create(
            conversation=conversation,
            content=message_content,
            is_user=True
        )

        # Если это ответ на уточняющий вопрос, обрабатываем его особым образом
        if clarification_response:
            # Получаем историю беседы с уточняющими вопросами
            conversation_messages = conversation.messages.order_by('created_at')
            
            # Находим последний уточняющий вопрос
            last_clarifying_message = None
            user_question = None
            clarifications = []
            
            for i, msg in enumerate(conversation_messages):
                if not msg.is_user and "уточните" in msg.content.lower():
                    last_clarifying_message = msg
                    # Ищем исходный вопрос пользователя
                    if i > 0 and conversation_messages[i-1].is_user:
                        user_question = conversation_messages[i-1].content
            
            if user_question and last_clarifying_message:
                # Создаем пару (уточняющий вопрос, ответ)
                clarifications = [(last_clarifying_message.content, message_content)]
                
                # Отправляем запрос в Perplexity API с исходным вопросом и уточнениями
                try:
                    ai_response = PerplexityService.make_request(user_question, clarifications)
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
                    'citations': ai_response.get('citations', [])
                })
            
            # Если что-то пошло не так с обработкой уточнений, продолжаем как с обычным вопросом
        
        # Если это новый вопрос (не ответ на уточнение), проводим валидацию
        # Шаг 1: Проверяем, относится ли вопрос к налогам и насколько он ясен
        validation_result = QuestionValidator.validate_question(message_content)
        is_tax_related = validation_result.get('is_tax_related', True)
        clarity_confidence = validation_result.get('clarity_confidence', 0)
        
        # Если вопрос не относится к налогам, сообщаем пользователю
        if not is_tax_related:
            refusal_message = "[REFUSAL] Извините, я специализируюсь только на вопросах налогообложения в РФ. Этот вопрос выходит за рамки моей экспертизы."
            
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
        
        # Если уровень ясности вопроса ниже 85%, запрашиваем уточнения
        if clarity_confidence < 85:
            # Шаг 2: Генерируем уточняющие вопросы с учетом уровня ясности
            clarifying_questions = ClarificationGenerator.generate_clarifying_questions(
                message_content, 
                clarity_confidence
            )
            
            # Формируем сообщение с уточняющими вопросами
            clarity_level = ""
            if clarity_confidence < 20:
                clarity_level = "крайне общий"
            elif clarity_confidence < 40:
                clarity_level = "недостаточно конкретный"
            elif clarity_confidence < 60:
                clarity_level = "требующий дополнительной информации"
            else:
                clarity_level = "почти конкретный"
            
            clarification_message = f"Ваш вопрос {clarity_level}. Для предоставления точного ответа, пожалуйста, уточните:\n\n"
            for i, question in enumerate(clarifying_questions, 1):
                clarification_message += f"{i}. {question}\n"
            
            # Сохраняем уточняющий вопрос как сообщение от системы
            Message.objects.create(
                conversation=conversation,
                content=clarification_message,
                is_user=False
            )
            
            return JsonResponse({
                'content': clarification_message,
                'conversation_id': conversation.id,
                'clarification_request': True,
                'clarity_confidence': clarity_confidence,
                'citations': []
            })
        
        # Шаг 3: Если вопрос релевантный и достаточно конкретный (clarity_confidence >= 85%), отправляем в Perplexity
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
            'citations': ai_response.get('citations', [])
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