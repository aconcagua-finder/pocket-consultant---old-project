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
from .models import Conversation, Message, Feedback, Citation, UserConversationSettings
from django.utils import timezone
from legal_ai.settings import LOGGER
# Импортируем расширенные сервисы если доступны, иначе базовые
from legal_ai.chat.services.llm_service import (
    PerplexityService,
    QuestionValidator,
    ExpertAnalysisService,
    LLMService,
    get_processing_mode,
    should_use_expert_analysis
)

@login_required
def chat_view(request):
    user = request.user
    user_tariff = user.tariff

    tariff_query_limit = user_tariff.query_limit
    tariff_start_date = user.tariff_start_date
    tariff_expiration_date = user.tariff_expiration_date
    referrer_query_quantity = user.referrer_query_quantity
    base_query_quantity = user.base_query_quantity
    auto_subscription = user.save_payment_method
    promo_code = user.promo_code
    referral_link = user.referral_link

    # Получаем все чаты пользователя с их настройками
    conversations = Conversation.objects.filter(user=user).prefetch_related(
        Prefetch(
            'userconversationsettings_set',
            queryset=UserConversationSettings.objects.filter(user=user),
            to_attr='user_settings'
        )
    ).order_by('-updated_at')[:50]

    # Разделяем на избранные и обычные чаты
    favorite_conversations = []
    recent_conversations = []
    
    for conv in conversations:
        # Проверяем настройки пользователя
        user_setting = conv.user_settings[0] if conv.user_settings else None
        if user_setting and user_setting.is_deleted:
            continue  # Пропускаем удаленные чаты
        
        # Добавляем в соответствующий список
        if user_setting and user_setting.is_favorite:
            favorite_conversations.append((conv, user_setting))
        else:
            recent_conversations.append((conv, user_setting))
    
    # Сортируем избранные по дате добавления в избранное
    favorite_conversations.sort(key=lambda x: x[1].favorited_at if x[1] and x[1].favorited_at else x[0].updated_at, reverse=True)
    
    conversations_html = ""
    
    # Добавляем секцию избранных чатов, если они есть
    if favorite_conversations:
        conversations_html += '<div class="conversations-section">'
        conversations_html += '<div class="section-header">Избранные чаты</div>'
        
        for conv, user_setting in favorite_conversations:
            first_message = conv.messages.all().first()
            
            # Используем пользовательское название, если есть
            if user_setting and user_setting.custom_title:
                title = user_setting.custom_title
            else:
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
            
            # Добавляем индикацию для экспертных чатов в начало названия
            expert_badge = '<span style="background: linear-gradient(135deg, #1E7B7B, #2BA5A0); color: white; padding: 1px 5px; border-radius: 3px; font-size: 10px; margin-right: 6px; display: inline-block; vertical-align: middle; font-weight: bold;">α</span>' if conv.is_expert else ''
            
            conversations_html += f"""
            <div id="{conv.pk}" class="conversation-item favorite" data-id="{conv.pk}" data-is-favorite="true" data-is-expert="{str(conv.is_expert).lower()}">
                <div class="conversation-content">
                    <div class="conversation-title">{expert_badge}{title}</div>
                </div>
                <div class="conversation-menu-trigger" onclick="event.stopPropagation(); showConversationMenu(event, {conv.pk}, true)">
                    <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                        <circle cx="8" cy="3" r="1.5" fill="currentColor"/>
                        <circle cx="8" cy="8" r="1.5" fill="currentColor"/>
                        <circle cx="8" cy="13" r="1.5" fill="currentColor"/>
                    </svg>
                </div>
            </div>
            """
        
        conversations_html += '</div>'
    
    # Добавляем секцию недавних чатов
    if recent_conversations:
        conversations_html += '<div class="conversations-section">'
        conversations_html += '<div class="section-header">Недавние чаты</div>'
        
        for conv, user_setting in recent_conversations[:30]:  # Ограничиваем недавние чаты
            first_message = conv.messages.all().first()
            
            # Используем пользовательское название, если есть
            if user_setting and user_setting.custom_title:
                title = user_setting.custom_title
            else:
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
            
            # Добавляем индикацию для экспертных чатов в начало названия
            expert_badge = '<span style="background: linear-gradient(135deg, #1E7B7B, #2BA5A0); color: white; padding: 1px 5px; border-radius: 3px; font-size: 10px; margin-right: 6px; display: inline-block; vertical-align: middle; font-weight: bold;">α</span>' if conv.is_expert else ''
            
            conversations_html += f"""
            <div id="{conv.pk}" class="conversation-item" data-id="{conv.pk}" data-is-favorite="false" data-is-expert="{str(conv.is_expert).lower()}">
                <div class="conversation-content">
                    <div class="conversation-title">{expert_badge}{title}</div>
                </div>
                <div class="conversation-menu-trigger" onclick="event.stopPropagation(); showConversationMenu(event, {conv.pk}, false)">
                    <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                        <circle cx="8" cy="3" r="1.5" fill="currentColor"/>
                        <circle cx="8" cy="8" r="1.5" fill="currentColor"/>
                        <circle cx="8" cy="13" r="1.5" fill="currentColor"/>
                    </svg>
                </div>
            </div>
            """
        
        conversations_html += '</div>'

    context = {
        'tariff_name': user_tariff.name,
        'tariff_query_limit': tariff_query_limit,
        'tariff_start_date': tariff_start_date,
        'tariff_expiration_date': tariff_expiration_date,
        'referrer_query_quantity': referrer_query_quantity,
        'base_query_quantity': base_query_quantity,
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

        # Сначала извлекаем сообщение пользователя для валидации
        user_message_content = None
        if isinstance(message_text, list):
            # Ищем последнее сообщение пользователя
            for msg in reversed(message_text):
                if msg.get('role') == 'user':
                    user_message_content = msg.get('content')
                    break
            # Если не нашли, берем последнее сообщение вообще
            if not user_message_content and message_text:
                user_message_content = message_text[-1].get('content')
        else:
            user_message_content = message_text
        
        if not user_message_content:
            return JsonResponse({'error': 'No user message found'}, status=400)
        
        # Для нового чата сначала делаем валидацию чтобы получить название
        chat_title = None
        validation_result = None
        service_category_id = None
        if not chat_id:
            # Валидация и получение названия для нового чата
            # Для первого сообщения тоже можем классифицировать для маркетинга
            validation_result = QuestionValidator.validate_question(user_message_content, include_marketing=True)
            chat_title = validation_result.get('chat_title', None)
            service_category_id = validation_result.get('service_category_id')
            
            # Если валидация не дала название, используем первые слова запроса
            if not chat_title or chat_title == 'Новый диалог':
                # Используем первые 27 символов из сообщения пользователя
                chat_title = user_message_content[:27] if user_message_content else "Новый диалог"
                chat_title = chat_title.replace("[ANSWER]", "").replace("[REFUSAL]", "")
                LOGGER.debug(f'Using fallback title from user message: {chat_title}')
            else:
                # AI сгенерировало название, НЕ обрезаем!
                # chat_title = chat_title[:27]  # Закомментировано - AI уже знает ограничение
                LOGGER.debug(f'Generated chat title by AI: {chat_title}')
        
        # Теперь получаем или создаем диалог
        if not chat_id:
            is_expert = data.get('is_expert', False)
            conversation = Conversation.objects.create(user=user, is_expert=is_expert)
            
            # Создаем настройки с автоматически сгенерированным названием
            if chat_title:
                UserConversationSettings.objects.create(
                    user=user,
                    conversation=conversation,
                    custom_title=chat_title[:255]  # Не обрезаем, поле поддерживает 255 символов
                )
                LOGGER.info(f'Created chat with auto-generated title: {chat_title}')
        else:
            conversation = Conversation.objects.filter(id=chat_id, user=user).first()
            
        # Сохраняем сообщение пользователя
        user_message = Message.objects.create(
            conversation=conversation,
            content=user_message_content,
            is_user=True
        )
        # Обновляем время последней активности диалога
        conversation.save(update_fields=['updated_at'])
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

        # ВАЛИДАЦИЯ ВОПРОСА
        # Для новых чатов валидация уже была сделана выше, для существующих делаем здесь
        if settings.OPENAI_API_KEY:
            if chat_id:
                # Для существующего чата делаем валидацию сейчас с маркетингом
                LOGGER.debug('Validating question with OpenAI...')
                # Включаем маркетинг только после первого сообщения
                include_marketing = conversation.messages.count() >= 2
                validation_result = QuestionValidator.validate_question(
                    user_message_content, 
                    include_marketing=include_marketing
                )
                # Обновляем service_category_id только если еще не определен
                if not service_category_id:
                    service_category_id = validation_result.get('service_category_id')
            
            # Проверяем результат валидации (для обоих случаев)
            if validation_result and not validation_result.get('should_answer', True):
                LOGGER.info(f'Question rejected by validator: {user_message_content[:50]}...')
                refusal_message = "[REFUSAL] Извините, я могу помочь только с юридическими и административными вопросами граждан РФ."
                assistant_message = Message.objects.create(
                    conversation=conversation,
                    content=refusal_message,
                    is_user=False
                )
                # Обновляем время последней активности диалога
                conversation.save(update_fields=['updated_at'])
                return JsonResponse({
                    'success': True,
                    'message': user_message.content,
                    'message_id': user_message.pk,
                    'assistant_message_id': assistant_message.pk,
                    'assistant_message': refusal_message,
                    'content': refusal_message,
                    'conversation_id': conversation.id,
                    'citations': []
                })

        # Отправляем запрос к AI сервису
        try:
            is_expert_mode = conversation.is_expert if conversation else False
            
            # Используем расширенный сервис с контекстом
            processing_mode = get_processing_mode(is_expert_mode, conversation)
            LOGGER.info(f'Processing mode: {processing_mode["mode_description"]}')
            
            # Используем уже извлеченный текст сообщения пользователя
            if processing_mode['use_expert_analysis']:
                # Двухэтапная обработка: Perplexity → GPT
                LOGGER.debug('Using expert analysis mode')
                search_results = PerplexityService.make_request(
                    user_message_content,
                    conversation=conversation,
                    is_first_message=processing_mode['is_first_message'],
                    is_expert=True
                )
                ai_response = ExpertAnalysisService.analyze_with_context(
                    user_message_content,
                    search_results,
                    conversation
                )
            else:
                # Стандартная обработка с контекстом
                ai_response = PerplexityService.make_request(
                    user_message_content,
                    conversation=conversation if not processing_mode['is_first_message'] else None,
                    is_first_message=processing_mode['is_first_message'],
                    is_expert=is_expert_mode
                )
            
            LOGGER.debug(f'AI service returned: {ai_response}')
            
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
        
        # МАРКЕТИНГ: Проверяем и вставляем рекламу если нужно
        try:
            from legal_ai.chat.models_marketing import MarketingServiceCategory, MarketingAdDisplay
            import random
            from django.utils import timezone
            from datetime import timedelta
            
            # Проверяем можем ли показать рекламу
            if service_category_id and not assistant_message_content.startswith('[REFUSAL]'):
                # Проверяем ограничения по показу
                three_hours_ago = timezone.now() - timedelta(hours=3)
                recent_display = MarketingAdDisplay.objects.filter(
                    user=user,
                    displayed_at__gte=three_hours_ago
                ).exists()
                
                conversation_has_ad = MarketingAdDisplay.objects.filter(
                    conversation=conversation
                ).exists()
                
                if not recent_display and not conversation_has_ad:
                    # Получаем категорию
                    category = MarketingServiceCategory.objects.filter(
                        id=service_category_id,
                        is_active=True
                    ).first()
                    
                    if category:
                        # Выбираем тип отображения
                        display_type = random.choice(['recommendation', 'users_also'])
                        
                        # Генерируем текст рекламы (markdown рендерер сам добавит target="_blank")
                        if category.has_promo and category.promo_text:
                            ad_text = f'\n\n---\n\n{category.promo_text}'
                        elif display_type == 'recommendation':
                            ad_text = f'\n\n---\n\nПо вашему запросу я могу рекомендовать услугу компании "Центр Финансового Управления" - [{category.service_title}]({category.service_url})'
                        else:
                            ad_text = f'\n\n---\n\nПользователи, которых интересовал аналогичный вопрос, обращались в компанию "Центр Финансового Управления" за услугой [{category.service_title}]({category.service_url})'
                        
                        # Добавляем рекламу к ответу
                        assistant_message_content = assistant_message_content + ad_text
                        
                        LOGGER.info(f'Marketing ad will be shown for category: {category.name}')
        
        except Exception as e:
            LOGGER.error(f'Error in marketing processing: {str(e)}')
            # В случае ошибки продолжаем без рекламы
        
        # Сохраняем ответ AI (с рекламой или без)
        assistant_message = Message.objects.create(
            conversation=conversation,
            content=assistant_message_content,
            is_user=False
        )
        if existing_citations:
            assistant_message.citations.add(*existing_citations)
            
        # Записываем показ рекламы если она была добавлена
        try:
            if service_category_id and 'ad_text' in locals() and category:
                MarketingAdDisplay.objects.create(
                    user=user,
                    conversation=conversation,
                    message=assistant_message,
                    service_category=category,
                    display_type=display_type
                )
                LOGGER.info(f'Marketing display recorded for user {user.id}')
        except Exception as e:
            LOGGER.error(f'Error recording marketing display: {str(e)}')
            
        # Обновляем время последней активности диалога
        conversation.save(update_fields=['updated_at'])
        
        # АСИНХРОННОЕ СЖАТИЕ (если настроен Celery и OpenAI)
        if settings.OPENAI_API_KEY and not assistant_message_content.startswith('[REFUSAL]'):
            try:
                from legal_ai.chat.tasks import compress_ai_message
                compress_ai_message.delay(assistant_message.pk)
                LOGGER.debug(f'Compression task scheduled for message {assistant_message.pk}')
            except ImportError:
                LOGGER.debug('Celery task not available, skipping compression')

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
    """Генерация HTML для списка диалогов с учетом пользовательских настроек"""
    conversations_html = ""
    
    # Получаем настройки пользователя для всех чатов
    user = conversations[0].user if conversations else None
    if user:
        user_settings = {
            us.conversation_id: us 
            for us in UserConversationSettings.objects.filter(
                user=user,
                conversation__in=conversations
            )
        }
    else:
        user_settings = {}
    
    for conv in conversations:
        # Проверяем, не удален ли чат
        setting = user_settings.get(conv.id)
        if setting and setting.is_deleted:
            continue  # Пропускаем удаленные чаты
        
        first_message = conv.first_user_message[0] if conv.first_user_message else None
        
        # Используем пользовательское название, если есть
        if setting and setting.custom_title:
            title = setting.custom_title
        else:
            title = first_message.content[:50] if first_message else "Новый диалог"
            title = title.replace("[ANSWER]", "").replace("[REFUSAL]", "")
        
        conversations_html += f"""
            <div class="conversation-item" data-id="{conv.id}">
                <div class="conversation-content">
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


@login_required
@require_POST
def rename_conversation(request, conversation_id):
    """Переименование чата пользователем"""
    try:
        conversation = Conversation.objects.get(id=conversation_id, user=request.user)
        data = json.loads(request.body)
        new_title = data.get('title', '').strip()
        
        if not new_title:
            return JsonResponse({'success': False, 'error': 'Название не может быть пустым'}, status=400)
        
        # Создаем или обновляем настройки пользователя для этого чата
        settings, created = UserConversationSettings.objects.get_or_create(
            user=request.user,
            conversation=conversation
        )
        settings.custom_title = new_title
        settings.save()
        
        return JsonResponse({'success': True, 'title': new_title})
        
    except Conversation.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Чат не найден'}, status=404)
    except Exception as e:
        LOGGER.error(f"Error renaming conversation {conversation_id}: {e}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_POST
def delete_conversation(request, conversation_id):
    """Мягкое удаление чата - помечаем как удаленный"""
    try:
        conversation = Conversation.objects.get(id=conversation_id, user=request.user)
        
        # Создаем или обновляем настройки пользователя для этого чата
        settings, created = UserConversationSettings.objects.get_or_create(
            user=request.user,
            conversation=conversation
        )
        settings.is_deleted = True
        settings.deleted_at = timezone.now()
        settings.save()
        
        return JsonResponse({'success': True})
        
    except Conversation.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Чат не найден'}, status=404)
    except Exception as e:
        LOGGER.error(f"Error deleting conversation {conversation_id}: {e}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def toggle_favorite_conversation(request, conversation_id):
    """Переключение статуса избранного для чата"""
    try:
        conversation = Conversation.objects.get(id=conversation_id, user=request.user)
        
        # Создаем или обновляем настройки пользователя для этого чата
        settings, created = UserConversationSettings.objects.get_or_create(
            user=request.user,
            conversation=conversation
        )
        
        # Переключаем статус избранного
        settings.is_favorite = not settings.is_favorite
        if settings.is_favorite:
            settings.favorited_at = timezone.now()
        else:
            settings.favorited_at = None
        settings.save()
        
        return JsonResponse({
            'success': True, 
            'is_favorite': settings.is_favorite
        })
        
    except Conversation.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Чат не найден'}, status=404)
    except Exception as e:
        LOGGER.error(f"Error toggling favorite for conversation {conversation_id}: {e}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)
