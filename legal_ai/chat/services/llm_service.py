import requests
import json
import logging
from typing import Dict, List, Any
from django.conf import settings
from .prompts import (
    VALIDATION_PROMPT, 
    FIRST_BASE_SYSTEM_PROMPT,    # Добавлен импорт
    BASE_SYSTEM_PROMPT, 
    FIRST_MESSAGE_SYSTEM_PROMPT, 
    EXPERT_SEARCH_PROMPT,
    INITIAL_EXPERT_SYSTEM_PROMPT,  # Добавлен импорт
    EXPERT_SYSTEM_PROMPT,
    PROMPT_COMPRESSION
)

# Получаем все настройки через django.conf.settings
PERPLEXITY_API_KEY = settings.PERPLEXITY_API_KEY
PERPLEXITY_CONFIG = settings.PERPLEXITY_CONFIG
LOGGER = settings.LOGGER
OPENAI_API_KEY = settings.OPENAI_API_KEY
OPENAI_PROXY_URL = settings.OPENAI_PROXY_URL
PERPLEXITY_SEARCH_DOMAINS = settings.PERPLEXITY_SEARCH_DOMAINS

class QuestionValidator:
    """
    Класс для проверки вопроса на соответствие тематике (правовые/административные вопросы РФ)
    """
    API_URL = OPENAI_PROXY_URL
    API_KEY = OPENAI_API_KEY
    MODEL = "gpt-4.1-mini"

    @classmethod
    def validate_question(cls, question_text: str, include_marketing: bool = False) -> Dict[str, Any]:
        # Проверяем наличие реального ключа
        if not cls.API_KEY:
            LOGGER.debug("OpenAI key not configured, skipping validation")
            return {"should_answer": True, "chat_title": "Новый диалог", "service_category_id": None}
            
        try:
            headers = {
                "Authorization": f"Bearer {cls.API_KEY}"
            }
            
            # Расширяем промпт если нужна классификация для маркетинга
            system_prompt = VALIDATION_PROMPT
            if include_marketing:
                from legal_ai.chat.models_marketing import MarketingServiceCategory
                active_categories = MarketingServiceCategory.objects.filter(is_active=True)
                
                if active_categories.exists():
                    categories_list = []
                    for cat in active_categories:
                        categories_list.append({
                            "id": cat.id,
                            "name": cat.name,
                            "keywords": cat.keywords
                        })
                    
                    marketing_addon = f"""
                    
                    Также определи, подходит ли запрос под одну из услуг компании:
                    {json.dumps(categories_list, ensure_ascii=False, indent=2)}
                    
                    Добавь в ответ поле "service_category_id" с ID подходящей категории или null.
                    """
                    system_prompt += marketing_addon
            
            payload = {
                "model": cls.MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question_text}
                ],
                "temperature": 0.1,
                "max_tokens": 200
            }
            
            response = requests.post(cls.API_URL, headers=headers, json=payload)
            response.raise_for_status()
            
            result = response.json()
            if not result.get('success'):
                raise Exception(f"API proxy error: {result}")
            
            analysis_text = result.get('answer', '{}')
            # Очищаем от возможных markdown блоков
            analysis_text = analysis_text.replace('```json', '').replace('```', '').strip()
                
            analysis_json = json.loads(analysis_text)
            return {
                "should_answer": analysis_json.get("should_answer", True),
                "chat_title": analysis_json.get("chat_title", "Новый диалог"),
                "service_category_id": analysis_json.get("service_category_id", None)
            }
            
        except Exception as e:
            LOGGER.error(f"Ошибка при валидации вопроса: {str(e)}")
            return {
                "should_answer": True,
                "chat_title": "Новый диалог",
                "service_category_id": None
            }

class PerplexityService:
    """
    Класс для взаимодействия с Perplexity API
    """
    api_key = PERPLEXITY_API_KEY
    url = 'https://api.perplexity.ai/chat/completions'
    model = 'sonar-pro'
    search_domains = PERPLEXITY_SEARCH_DOMAINS  # домены для поиска

    @staticmethod
    def make_request(message_content: str, conversation=None, is_first_message=False, is_expert=False) -> Dict[str, Any]:
        """
        Отправка запроса к Perplexity API с выбором правильного промпта
        
        Args:
            message_content: текст сообщения пользователя
            conversation: объект диалога для получения контекста
            is_first_message: флаг первого сообщения в диалоге
            is_expert: флаг экспертного режима
            
        Returns:
            Dict с ответом и цитатами от Perplexity
        """
        headers = {
            'Authorization': f'Bearer {PerplexityService.api_key}',
            'Content-Type': 'application/json'
        }

        # Логика выбора системного промпта
        selected_system_prompt = PerplexityService._select_system_prompt(is_expert, is_first_message)
        
        # Формирование сообщений для API
        # Контекст используем ТОЛЬКО если есть OpenAI ключ
        if conversation and not is_first_message and settings.OPENAI_API_KEY:
            # С OpenAI используем полный контекст - 15 пар
            messages = conversation.format_message_history_for_api(message_content, limit=15)
            messages = [{"role": "system", "content": selected_system_prompt}] + messages
            
            LOGGER.debug(f'Using conversation context with {len(messages)-1} message(s) (OpenAI enabled)')
            
        else:
            # Для обратной совместимости проверяем тип message_content
            if isinstance(message_content, list) and len(message_content) > 0:
                # Старый формат - список сообщений
                user_content = message_content[0].get('content', '')
            else:
                # Новый формат - строка
                user_content = message_content
                
            messages = [
                {"role": "system", "content": selected_system_prompt},
                {"role": "user", "content": user_content}
            ]
            LOGGER.debug('Using message without context')

        # Payload с высоким контекстом поиска
        config = PERPLEXITY_CONFIG
        
        # Формируем web_search_options для контекста поиска
        web_search_options = {
            'search_context_size': config['search_context_size_expert'] if is_expert else config['search_context_size_normal']
        }
            
        payload = {
            'model': PerplexityService.model,
            'messages': messages,
            'temperature': config['temperature'],
            'max_tokens': config['max_tokens_expert'] if is_expert else config['max_tokens_normal'],
            'web_search_options': web_search_options
        }
        
        # Добавляем фильтр доменов на верхний уровень payload (согласно документации Perplexity API)
        if PerplexityService.search_domains:
            payload['search_domain_filter'] = PerplexityService.search_domains
        
        # Логируем полный payload для отладки
        LOGGER.debug(f'=== PERPLEXITY API PAYLOAD ===')
        LOGGER.debug(f'Model: {payload["model"]}')
        LOGGER.debug(f'Temperature: {payload["temperature"]}')
        LOGGER.debug(f'Max tokens: {payload["max_tokens"]}')
        LOGGER.debug(f'Search context size: {web_search_options["search_context_size"]}')
        if 'search_domain_filter' in payload:
            LOGGER.debug(f'Domain filter (TOP LEVEL): {payload["search_domain_filter"]}')
        else:
            LOGGER.debug('Domain filter: NOT SET')
        LOGGER.debug(f'Full payload structure: {json.dumps({k: v if k != "messages" else f"[{len(v)} messages]" for k, v in payload.items()}, indent=2)}')
        
        if is_expert:
            LOGGER.debug(f'Expert mode with search_context_size={web_search_options["search_context_size"]} and domains: {", ".join(PerplexityService.search_domains) if PerplexityService.search_domains else "no domain filter"}')
        else:
            LOGGER.debug(f'Normal mode with search_context_size={web_search_options["search_context_size"]} and domains: {", ".join(PerplexityService.search_domains) if PerplexityService.search_domains else "no domain filter"}')

        try:
            response = requests.post(
                PerplexityService.url,
                headers=headers,
                json=payload
            )
            
            if response.status_code != 200:
                LOGGER.error(f'Perplexity API ошибка {response.status_code}: {response.text}')
            
            response.raise_for_status()
            
            ai_response = response.json()
            ai_response_content = ai_response['choices'][0]['message']['content']
            citations = ai_response.get('citations', [])
            
            LOGGER.debug(f'Perplexity поиск с контекстом: {payload["web_search_options"]["search_context_size"]}')

            return {
                'content': ai_response_content,
                'citations': citations
            }

        except requests.exceptions.RequestException as e:
            LOGGER.error(f'Ошибка запроса к Perplexity: {str(e)}')
            raise 

    @staticmethod
    def _select_system_prompt(is_expert: bool, is_first_message: bool) -> str:
        """
        Выбор системного промпта в зависимости от режима и этапа диалога
        
        Args:
            is_expert: флаг экспертного режима
            is_first_message: флаг первого сообщения
            
        Returns:
            Текст выбранного системного промпта
        """
        if not is_expert:
            # Обычный режим: различаем первое и последующие сообщения
            if is_first_message:
                LOGGER.debug('Selected: FIRST_BASE_SYSTEM_PROMPT (обычный режим, первое сообщение)')
                return FIRST_BASE_SYSTEM_PROMPT
            else:
                LOGGER.debug('Selected: BASE_SYSTEM_PROMPT (обычный режим, продолжение)')
                return BASE_SYSTEM_PROMPT
        
        elif is_first_message:
            # Экспертный режим, первое сообщение: промпт с уточняющими вопросами
            LOGGER.debug('Selected: FIRST_MESSAGE_SYSTEM_PROMPT (экспертный режим, первое сообщение)')
            return FIRST_MESSAGE_SYSTEM_PROMPT
        
        else:
            # Экспертный режим, продолжение: поисковый промпт
            LOGGER.debug('Selected: EXPERT_SEARCH_PROMPT (экспертный режим, продолжение)')
            return EXPERT_SEARCH_PROMPT

def get_expert_message_stage(conversation) -> str:
    """
    Определяет стадию сообщения пользователя в экспертном режиме
    
    Args:
        conversation: объект диалога
        
    Returns:
        "first" - первое сообщение (уточняющие вопросы)
        "second" - второе сообщение (первый полный анализ) 
        "continuation" - третье и далее (контекстный анализ)
    """
    if not conversation:
        return "first"
    
    user_count = conversation.messages.filter(is_user=True).count()
    if user_count == 1:
        return "first"
    elif user_count == 2:
        return "second"
    else:
        return "continuation"

class ExpertAnalysisService:
    """
    Сервис для экспертного анализа с использованием GPT-5 
    на основе результатов поиска от Perplexity
    """
    # Правильный URL для v2 API: https://turkish.cfu24.ru/v2/get-gpt-answer/
    API_URL = "https://turkish.cfu24.ru/v2/get-gpt-answer/"
    API_KEY = OPENAI_API_KEY
    MODEL = "gpt-5"

    @classmethod
    def analyze_with_context(cls, user_message: str, search_results: Dict[str, Any], conversation) -> Dict[str, Any]:
        """
        Проводит экспертный анализ на основе результатов поиска и контекста диалога
        
        Args:
            user_message: исходный запрос пользователя
            search_results: результаты поиска от Perplexity (content + citations)
            conversation: объект диалога для получения контекста
            
        Returns:
            Dict с экспертным анализом и цитатами
        """
        # Проверяем наличие реального ключа
        if not cls.API_KEY:
            LOGGER.warning("OpenAI key not configured, returning Perplexity results as-is")
            return search_results  # Возвращаем результаты Perplexity без дополнительного анализа
        try:
            # Определяем стадию экспертного режима
            expert_stage = get_expert_message_stage(conversation)
            
            # Формируем контекст диалога
            context = cls._build_context_for_expert(conversation, user_message)
            LOGGER.debug(f"Построен контекст для экспертного анализа: {len(context['recent_pairs'])} недавних пар, {len(context['compressed_pairs'])} сжатых пар")
            
            # Формируем полный запрос для GPT
            expert_request = cls._prepare_expert_request(user_message, search_results, context, expert_stage)
            
            # Отправляем запрос к GPT-5
            expert_response = cls._send_to_gpt(expert_request, expert_stage)
            
            return {
                'content': expert_response,
                'citations': search_results.get('citations', [])  # Передаем цитаты от Perplexity
            }
            
        except Exception as e:
            LOGGER.error(f"Ошибка в экспертном анализе: {str(e)}")
            # В случае ошибки возвращаем результат поиска как fallback
            raise Exception(f"Экспертный анализ недоступен: {str(e)}")

    @classmethod
    def _build_context_for_expert(cls, conversation, current_message: str) -> Dict[str, Any]:
        """
        Формирует контекст диалога для экспертного анализа
        
        Args:
            conversation: объект диалога
            current_message: текущее сообщение пользователя
            
        Returns:
            Dict с контекстом: recent_pairs (3 полных) + compressed_pairs (до 12 сжатых)
        """
        # Получаем все сообщения диалога, исключая текущее
        all_messages = list(conversation.messages.order_by('created_at'))
        
        # Формируем пары user->assistant
        message_pairs = []
        i = 0
        while i < len(all_messages) - 1:
            current_msg = all_messages[i]
            next_msg = all_messages[i + 1]
            
            if current_msg.is_user and not next_msg.is_user:
                # Пропускаем отказы
                if '[REFUSAL]' not in next_msg.content:
                    message_pairs.append({
                        'user_content': current_msg.content,
                        'ai_content': next_msg.content,
                        'ai_content_compressed': next_msg.content_compressed
                    })
                i += 2
            else:
                i += 1
        
        # Разделяем на недавние (полные) и старые (сжатые)
        recent_pairs = message_pairs[-3:] if len(message_pairs) > 3 else message_pairs
        compressed_pairs = message_pairs[:-3] if len(message_pairs) > 3 else []
        
        return {
            'recent_pairs': recent_pairs,
            'compressed_pairs': compressed_pairs[-12:]  # Максимум 12 старых пар
        }

    @classmethod
    def _prepare_expert_request(cls, user_message: str, search_results: Dict[str, Any], context: Dict[str, Any], expert_stage: str) -> List[Dict[str, str]]:
        """
        Подготавливает запрос для GPT API с правильным промптом
        
        Args:
            user_message: сообщение пользователя
            search_results: результаты поиска от Perplexity
            context: контекст диалога
            expert_stage: стадия экспертного режима
           
        Returns:
            List сообщений для GPT API
        """
        # Выбираем правильный системный промпт в зависимости от стадии
        if expert_stage == "second":
            system_prompt = INITIAL_EXPERT_SYSTEM_PROMPT
            LOGGER.debug("Using INITIAL_EXPERT_SYSTEM_PROMPT for second message")
        else:  # "continuation"
            system_prompt = EXPERT_SYSTEM_PROMPT
            LOGGER.debug("Using EXPERT_SYSTEM_PROMPT for continuation")
        
        # Формируем контекст диалога для промпта
        context_text = ""
        
        # Добавляем сжатые пары (если есть)
        if context['compressed_pairs']:
            context_text += "=== ПРЕДЫДУЩИЙ КОНТЕКСТ ДИАЛОГА (сжато) ===\n"
            for i, pair in enumerate(context['compressed_pairs'], 1):
                ai_content = pair['ai_content_compressed'] if pair['ai_content_compressed'] else pair['ai_content']
                context_text += f"Вопрос {i}: {pair['user_content']}\n"
                context_text += f"Ответ {i}: {ai_content}\n\n"
        
        # Добавляем недавние пары (полностью)
        if context['recent_pairs']:
            context_text += "=== НЕДАВНИЙ КОНТЕКСТ ДИАЛОГА (полностью) ===\n"
            for i, pair in enumerate(context['recent_pairs'], 1):
                context_text += f"Вопрос {i}: {pair['user_content']}\n"
                context_text += f"Ответ {i}: {pair['ai_content']}\n\n"
        
        # КЛЮЧЕВОЕ: Определяем что анализировать
        if context['recent_pairs'] and len(context['recent_pairs']) >= 1:
            # Если есть история диалога, значит это продолжение после уточняющих вопросов
            first_user_question = context['recent_pairs'][0]['user_content']  # Изначальный вопрос
            current_user_response = user_message  # Ответ на уточняющие вопросы
            
            analysis_instruction = f"""
=== ЗАДАЧА АНАЛИЗА ===
ИЗНАЧАЛЬНЫЙ ВОПРОС КЛИЕНТА: {first_user_question}

ОТВЕТ КЛИЕНТА НА УТОЧНЯЮЩИЕ ВОПРОСЫ: {current_user_response}

ВАЖНО: Вы должны дать экспертный ответ на ИЗНАЧАЛЬНЫЙ вопрос клиента, используя информацию из его ответов на уточняющие вопросы и результаты поиска. НЕ отвечайте только на уточняющие вопросы - отвечайте на главный вопрос с учетом всех деталей.
"""
        else:
            # Первый экспертный анализ (редкий случай)
            analysis_instruction = f"""
=== ЗАДАЧА АНАЛИЗА ===
ВОПРОС КЛИЕНТА: {user_message}

Проведите полный экспертный анализ этого вопроса на основе результатов поиска.
"""
        
        # Формируем полный запрос пользователя
        user_request = f"""
{analysis_instruction}

=== РЕЗУЛЬТАТЫ ПОИСКА ОТ PERPLEXITY ===
{search_results.get('content', '')}

{context_text}

Проведите экспертный анализ с учетом всего контекста диалога и результатов поиска.
"""
        
        return [
            {"role": "user", "content": user_request.strip()}
        ]

    @classmethod
    def _send_to_gpt(cls, messages: List[Dict[str, str]], expert_stage: str) -> str:
        """
        Отправляет запрос к GPT-5 через OpenAI прокси v2
        
        Args:
            messages: список сообщений для GPT API (только user content)
            expert_stage: стадия экспертного режима для выбора промпта
            
        Returns:
            Ответ от GPT-5
        """
        try:
            headers = {
                "Authorization": f"Bearer {cls.API_KEY}",
                "Content-Type": "application/json"
            }
            
            # Выбираем системный промпт в зависимости от стадии
            if expert_stage == "second":
                system_prompt = INITIAL_EXPERT_SYSTEM_PROMPT
            else:
                system_prompt = EXPERT_SYSTEM_PROMPT
            
            # Формируем input для v2 API (поле input, не messages!)
            full_input = [
                {"role": "system", "content": system_prompt}
            ] + messages
            
            # Формируем payload согласно документации v2 API
            payload = {
                "model": cls.MODEL,
                "input": full_input,  # v2 использует input, не messages!
                "max_output_tokens": 4096  # v2 использует max_output_tokens как показал разраб!
            }
            # Примечание: temperature не поддерживается в v2 API для GPT-5
            
            LOGGER.debug(f"Отправляем запрос к GPT-5 v2: {len(full_input)} сообщений, stage={expert_stage}")
            
            response = requests.post(cls.API_URL, headers=headers, json=payload)
            response.raise_for_status()
            
            result = response.json()
            if result.get('success'):
                expert_analysis = result.get('answer')
                LOGGER.debug(f"Получен экспертный анализ: {len(expert_analysis)} символов")
                return expert_analysis
            else:
                error_msg = result.get('error', 'Unknown error')
                raise Exception(f"GPT-5 v2 API error: {error_msg}")
                
        except Exception as e:
            LOGGER.error(f"Ошибка запроса к GPT-5 v2: {str(e)}")
            raise


class LLMService:
    """
    Сервис для выполнения вспомогательных операций с языковыми моделями,
    таких как сжатие текста, обобщение и т.д.
    """
    
    @staticmethod
    def compress_message(message_content: str) -> str:
        """
        Сжимает содержимое сообщения с сохранением ключевой правовой информации
        
        Args:
            message_content: исходный текст сообщения
            
        Returns:
            Сжатая версия сообщения
        """
        # Реализация сжатия через OpenAI API если нужно
        # Пока возвращаем исходный текст
        return message_content


# Вспомогательные функции для определения режима обработки

def should_use_expert_analysis(is_expert: bool, is_first_message: bool) -> bool:
    """
    Определяет нужен ли экспертный анализ (двухэтапная обработка)
    
    Args:
        is_expert: флаг экспертного режима
        is_first_message: флаг первого сообщения
        
    Returns:
        True если нужна двухэтапная обработка Perplexity → GPT
    """
    # Условия для экспертного анализа:
    # 1. Есть OpenAI ключ
    # 2. Экспертный режим
    # 3. НЕ первое сообщение
    use_expert = bool(settings.OPENAI_API_KEY) and is_expert and not is_first_message
    
    LOGGER.debug(f"should_use_expert_analysis: has_key={bool(settings.OPENAI_API_KEY)}, is_expert={is_expert}, is_first_message={is_first_message} → {use_expert}")
    return use_expert


def is_first_user_message_in_conversation(conversation) -> bool:
    """
    Точно определяет является ли текущее сообщение первым от пользователя в диалоге
    
    Args:
        conversation: объект диалога
        
    Returns:
        True если это первое сообщение пользователя, False иначе
    """
    if not conversation:
        # Если диалога нет, значит он будет создан и это первое сообщение
        return True
    
    user_messages_count = conversation.messages.filter(is_user=True).count()
    is_first = user_messages_count == 1  # 1 потому что текущее сообщение уже добавлено
    
    LOGGER.debug(f"is_first_user_message: conversation_id={conversation.id}, user_messages={user_messages_count} → {is_first}")
    return is_first


def get_processing_mode(is_expert: bool, conversation) -> Dict[str, Any]:
    """
    Определяет режим обработки сообщения и возвращает параметры
    
    Args:
        is_expert: флаг экспертного режима
        conversation: объект диалога
        
    Returns:
        Dict с параметрами обработки:
        - use_expert_analysis: нужна ли двухэтапная обработка (Perplexity → GPT)
        - is_first_message: первое ли это сообщение
        - mode_description: описание режима для логов
    """
    is_first_message = is_first_user_message_in_conversation(conversation)
    
    # Определяем номер сообщения пользователя в экспертном режиме
    user_message_number = 1  # по умолчанию первое
    if conversation and is_expert:
        user_message_number = conversation.messages.filter(is_user=True).count()
    
    # Логика выбора режима обработки
    if not is_expert:
        # Обычный режим: всегда простая обработка через Sonar Pro
        use_expert_analysis = False
        mode_description = "ОБЫЧНЫЙ режим"
        
    elif is_first_message:
        # Экспертный режим, первое сообщение: уточняющие вопросы через Sonar Pro
        use_expert_analysis = False
        mode_description = "ЭКСПЕРТНЫЙ режим, ПЕРВОЕ сообщение (уточняющие вопросы)"
        
    else:
        # Экспертный режим, остальные сообщения: используем экспертный анализ если есть OpenAI
        # Sonar Pro с high search context → GPT анализ (если есть ключ)
        use_expert_analysis = bool(settings.OPENAI_API_KEY)
        mode_description = f"ЭКСПЕРТНЫЙ режим, ПРОДОЛЖЕНИЕ ({'Sonar Pro → GPT анализ' if settings.OPENAI_API_KEY else 'Sonar Pro без контекста'})"
    
    result = {
        'use_expert_analysis': use_expert_analysis,
        'is_first_message': is_first_message,
        'mode_description': mode_description,
        'user_message_number': user_message_number
    }
    
    LOGGER.info(f"Режим обработки: {mode_description} (сообщение #{user_message_number})")
    return result