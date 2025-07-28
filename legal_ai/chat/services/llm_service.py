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