import requests
import json
import logging
from legal_ai.settings import PERPLEXITY_API_KEY, OPENAI_API_KEY, LOGGER, PERPLEXITY_SEARCH_DOMAINS, OPENAI_PROXY_URL
from typing import Dict, List, Any
from .prompts import (
    VALIDATION_PROMPT, 
    BASE_SYSTEM_PROMPT, 
    FIRST_MESSAGE_SYSTEM_PROMPT, 
    EXPERT_SEARCH_PROMPT,
    PROMPT_COMPRESSION
)

class QuestionValidator:
    """
    Класс для проверки вопроса на соответствие тематике (правовые/административные вопросы РФ)
    """
    API_URL = OPENAI_PROXY_URL
    API_KEY = OPENAI_API_KEY
    MODEL = "gpt-4.1-mini"

    @classmethod
    def validate_question(cls, question_text: str) -> Dict[str, Any]:
        try:
            headers = {
                "Authorization": f"Bearer {cls.API_KEY}"
            }
            
            payload = {
                "model": cls.MODEL,
                "messages": [
                    {"role": "system", "content": VALIDATION_PROMPT},
                    {"role": "user", "content": question_text}
                ],
                "temperature": 0.2
            }
            
            response = requests.post(cls.API_URL, headers=headers, json=payload)
            response.raise_for_status()
            
            if response.status_code == 200 and response.json().get('success'):
                analysis_text = response.json().get('answer')
            else:
                raise Exception(f"Proxy error: {response.status_code}")
            
            analysis_json = json.loads(analysis_text)
            return {
                "should_answer": analysis_json.get("should_answer", True)
            }
            
        except Exception as e:
            LOGGER.error(f"Ошибка при валидации вопроса: {str(e)}")
            return {
                "should_answer": True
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
        if conversation and not is_first_message:
            messages = conversation.format_message_history_for_api(message_content, limit=15)
            messages = [{"role": "system", "content": selected_system_prompt}] + messages
            
            LOGGER.debug(f'Using conversation context with {len(messages)-1} message(s)')
            
        else:
            messages = [
                {"role": "system", "content": selected_system_prompt},
                {"role": "user", "content": message_content}
            ]
            LOGGER.debug('Using message without context')

        payload = {
            'model': PerplexityService.model,
            'messages': messages,
            'search_domain_filter': PerplexityService.search_domains
        }

        try:
            response = requests.post(
                PerplexityService.url,
                headers=headers,
                json=payload
            )
            
            if response.status_code != 200:
                LOGGER.error(f'🚨 Perplexity API ошибка {response.status_code}: {response.text}')
            
            response.raise_for_status()
            
            ai_response = response.json()
            ai_response_content = ai_response['choices'][0]['message']['content']
            citations = ai_response.get('citations', [])
            
            LOGGER.debug(f'🔍 Perplexity поиск ограничен доменами: {", ".join(PerplexityService.search_domains)}')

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
            # Обычный режим: всегда базовый промпт
            LOGGER.debug('Selected: BASE_SYSTEM_PROMPT (обычный режим)')
            return BASE_SYSTEM_PROMPT
        
        elif is_first_message:
            # Экспертный режим, первое сообщение: промпт с уточняющими вопросами
            LOGGER.debug('Selected: FIRST_MESSAGE_SYSTEM_PROMPT (экспертный режим, первое сообщение)')
            return FIRST_MESSAGE_SYSTEM_PROMPT
        
        else:
            # Экспертный режим, продолжение: поисковый промпт
            LOGGER.debug('Selected: EXPERT_SEARCH_PROMPT (экспертный режим, продолжение)')
            return EXPERT_SEARCH_PROMPT

class ExpertAnalysisService:
    """
    Сервис для экспертного анализа с использованием GPT-4.1 
    на основе результатов поиска от Perplexity
    """
    API_URL = OPENAI_PROXY_URL
    API_KEY = OPENAI_API_KEY
    MODEL = "gpt-4.1"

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
        try:
            # Формируем контекст диалога
            context = cls._build_context_for_expert(conversation, user_message)
            LOGGER.debug(f"Построен контекст для экспертного анализа: {len(context['recent_pairs'])} недавних пар, {len(context['compressed_pairs'])} сжатых пар")
            
            # Формируем полный запрос для GPT
            expert_request = cls._prepare_expert_request(user_message, search_results, context)
            
            # Отправляем запрос к GPT-4.1
            expert_response = cls._send_to_gpt(expert_request)
            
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
        
        # Формируем пары сообщений (user -> assistant)
        message_pairs = []
        i = 0
        while i < len(all_messages) - 1:
            current_msg = all_messages[i]
            next_msg = all_messages[i + 1]
            
            # Ищем пару user -> assistant
            if current_msg.is_user and not next_msg.is_user:
                # Используем сжатое содержимое если есть, иначе оригинальное
                ai_content = next_msg.get_clean_content()
                
                message_pairs.append({
                    'user_content': current_msg.content,
                    'ai_content': ai_content,
                    'ai_content_compressed': next_msg.content_compressed,
                    'created_at': next_msg.created_at
                })
                i += 2
            else:
                i += 1
        
        # Разделяем на недавние (полные) и старые (сжатые)
        recent_pairs = message_pairs[-3:] if len(message_pairs) > 3 else message_pairs
        compressed_pairs = message_pairs[:-3] if len(message_pairs) > 3 else []
        compressed_pairs = compressed_pairs[-12:]  # Максимум 12 сжатых пар
        
        LOGGER.debug(f"Контекст: {len(recent_pairs)} недавних пар, {len(compressed_pairs)} сжатых пар")
        
        return {
            'recent_pairs': recent_pairs,
            'compressed_pairs': compressed_pairs,
            'current_message': current_message
        }

    @classmethod
    def _prepare_expert_request(cls, user_message: str, search_results: Dict[str, Any], context: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        Подготавливает запрос для GPT с системным промптом, контекстом и результатами поиска
        
        Args:
            user_message: исходный запрос пользователя
            search_results: результаты поиска от Perplexity
            context: контекст диалога
            
        Returns:
            List сообщений для GPT API
        """
        from .prompts import EXPERT_SYSTEM_PROMPT
        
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
        
        # Формируем полный запрос пользователя
        user_request = f"""
=== ТЕКУЩИЙ ЗАПРОС ПОЛЬЗОВАТЕЛЯ ===
{user_message}

=== РЕЗУЛЬТАТЫ ПОИСКА ОТ PERPLEXITY ===
{search_results.get('content', '')}

{context_text}

Проведите экспертный анализ с учетом всего контекста диалога и результатов поиска.
"""
        
        return [
            {"role": "system", "content": EXPERT_SYSTEM_PROMPT},
            {"role": "user", "content": user_request.strip()}
        ]

    @classmethod
    def _send_to_gpt(cls, messages: List[Dict[str, str]]) -> str:
        """
        Отправляет запрос к GPT-4.1 через OpenAI прокси
        
        Args:
            messages: список сообщений для GPT API
            
        Returns:
            Ответ от GPT-4.1
        """
        try:
            headers = {
                "Authorization": f"Bearer {cls.API_KEY}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": cls.MODEL,
                "messages": messages,
                "temperature": 0.3,
                "max_tokens": 4096
            }
            
            LOGGER.debug(f"Отправляем запрос к GPT-4.1: {len(messages)} сообщений")
            
            response = requests.post(cls.API_URL, headers=headers, json=payload)
            response.raise_for_status()
            
            if response.status_code == 200 and response.json().get('success'):
                expert_analysis = response.json().get('answer')
                LOGGER.debug(f"Получен экспертный анализ: {len(expert_analysis)} символов")
                return expert_analysis
            else:
                raise Exception(f"GPT API proxy error: {response.status_code}")
                
        except Exception as e:
            LOGGER.error(f"Ошибка запроса к GPT-4.1: {str(e)}")
            raise


class LLMService:
    """
    Сервис для выполнения вспомогательных операций с языковыми моделями,
    таких как сжатие текста, обобщение и т.д.
    """
    API_URL = OPENAI_PROXY_URL
    API_KEY = OPENAI_API_KEY
    MODEL = "gpt-4.1-nano"

    @classmethod
    def compress_message(cls, text: str) -> str:
        try:
            headers = {
                "Authorization": f"Bearer {cls.API_KEY}"
            }
            
            payload = {
                "model": cls.MODEL,
                "messages": [
                    {"role": "system", "content": PROMPT_COMPRESSION},
                    {"role": "user", "content": text}
                ],
                "temperature": 0.4,
                "max_tokens": 1024
            }
            
            response = requests.post(cls.API_URL, headers=headers, json=payload)
            response.raise_for_status()
            
            if response.status_code == 200 and response.json().get('success'):
                compressed_text = response.json().get('answer')
            else:
                raise Exception(f"Proxy error: {response.status_code}")
            LOGGER.debug(f"Original size: {len(text)} chars, Compressed size: {len(compressed_text)} chars")
            
            return compressed_text
            
        except Exception as e:
            LOGGER.error(f"Error compressing message: {str(e)}")
            return f"[СЖАТИЕ НЕ УДАЛОСЬ] {text}"


# Вспомогательные функции для определения этапов обработки

def should_use_expert_analysis(is_expert: bool, is_first_message: bool) -> bool:
    """
    Определяет нужно ли использовать двухэтапную обработку (Perplexity → GPT)
    
    Args:
        is_expert: флаг экспертного режима
        is_first_message: флаг первого сообщения в диалоге
        
    Returns:
        True если нужна двухэтапная обработка, False для обычной
    """
    # Двухэтапная обработка только для экспертного режима и НЕ первого сообщения
    use_expert = is_expert and not is_first_message
    
    LOGGER.debug(f"should_use_expert_analysis: is_expert={is_expert}, is_first_message={is_first_message} → {use_expert}")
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
        - use_expert_analysis: нужна ли двухэтапная обработка
        - is_first_message: первое ли это сообщение
        - mode_description: описание режима для логов
    """
    is_first_message = is_first_user_message_in_conversation(conversation)
    use_expert_analysis = should_use_expert_analysis(is_expert, is_first_message)
    
    # Определяем описание режима для логов
    if not is_expert:
        mode_description = "ОБЫЧНЫЙ режим"
    elif is_first_message:
        mode_description = "ЭКСПЕРТНЫЙ режим, ПЕРВОЕ сообщение (уточняющие вопросы)"
    else:
        mode_description = "ЭКСПЕРТНЫЙ режим, ПРОДОЛЖЕНИЕ (двухэтапная обработка)"
    
    result = {
        'use_expert_analysis': use_expert_analysis,
        'is_first_message': is_first_message,
        'mode_description': mode_description
    }
    
    LOGGER.info(f"Режим обработки: {mode_description}")
    return result