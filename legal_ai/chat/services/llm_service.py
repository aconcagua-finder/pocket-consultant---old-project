import requests
import json
import logging
from legal_ai.settings import PERPLEXITY_API_KEY, OPENAI_API_KEY, LOGGER
from typing import Dict, List, Any
from .prompts import VALIDATION_PROMPT, SYSTEM_PROMPT, FIRST_MESSAGE_SYSTEM_PROMPT, PROMPT_COMPRESSION

class QuestionValidator:
    """
    Класс для проверки вопроса на соответствие тематике (правовые/административные вопросы РФ)
    """
    API_URL = "https://api.openai.com/v1/chat/completions"
    API_KEY = OPENAI_API_KEY
    MODEL = "gpt-4.1-mini"

    @classmethod
    def validate_question(cls, question_text: str) -> Dict[str, Any]:
        """
        Проверяет вопрос на соответствие тематике
        """
        try:
            headers = {
                "Authorization": f"Bearer {cls.API_KEY}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": cls.MODEL,
                "messages": [
                    {"role": "system", "content": VALIDATION_PROMPT},
                    {"role": "user", "content": question_text}
                ],
                "temperature": 0.2  # Низкая температура для детерминированных ответов
            }
            
            response = requests.post(cls.API_URL, headers=headers, json=payload)
            response.raise_for_status()
            
            response_data = response.json()
            analysis_text = response_data["choices"][0]["message"]["content"]
            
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
    system_prompt = SYSTEM_PROMPT

    @staticmethod
    def make_request(message_content: str, conversation=None, is_first_message=False) -> Dict[str, Any]:
        """
        Отправляет запрос к Perplexity API с учетом контекста диалога.

        :param message_content: str - текст вопроса пользователя
        :param conversation: Conversation - объект беседы для получения контекста (может быть None)
        :param is_first_message: bool - является ли это первым сообщением в диалоге
        :return: dict - ответ от API (содержимое и цитаты)
        """
        headers = {
            'Authorization': f'Bearer {PerplexityService.api_key}',
            'Content-Type': 'application/json'
        }

        if is_first_message:
            selected_system_prompt = FIRST_MESSAGE_SYSTEM_PROMPT
            LOGGER.debug('Using FIRST_MESSAGE_SYSTEM_PROMPT')
        else:
            selected_system_prompt = PerplexityService.system_prompt
            LOGGER.debug('Using regular SYSTEM_PROMPT')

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
        }

        payload_summary = {
            'model': payload['model'],
            'messages_count': len(payload['messages']),
            'first_message_mode': is_first_message,
            'total_chars': sum(len(msg['content']) for msg in payload['messages'])
        }
        LOGGER.debug(f'Payload summary: {payload_summary}')

        try:
            response = requests.post(
                PerplexityService.url,
                headers=headers,
                json=payload
            )
            response.raise_for_status()

            ai_response = response.json()
            ai_response_content = ai_response['choices'][0]['message']['content']
            citations = ai_response.get('citations', [])

            return {
                'content': ai_response_content,
                'citations': citations
            }

        except requests.exceptions.RequestException as e:
            LOGGER.error(f'Error in Perplexity API request: {str(e)}')
            raise

class LLMService:
    """
    Сервис для выполнения вспомогательных операций с языковыми моделями,
    таких как сжатие текста, обобщение и т.д.
    """
    API_URL = "https://api.openai.com/v1/chat/completions"
    API_KEY = OPENAI_API_KEY
    MODEL = "gpt-4.1-nano"

    @classmethod
    def compress_message(cls, text: str) -> str:
        """
        Сжимает сообщение, сохраняя ключевую информацию, но удаляя детали, форматирование и источники.
        """
        try:
            headers = {
                "Authorization": f"Bearer {cls.API_KEY}",
                "Content-Type": "application/json"
            }
            
            # Создаем запрос к API с промптом для сжатия
            payload = {
                "model": cls.MODEL,
                "messages": [
                    {"role": "system", "content": PROMPT_COMPRESSION},
                    {"role": "user", "content": text}
                ],
                "temperature": 0.4,
                "max_tokens": 1024
            }
            
            # Отправляем запрос к API
            response = requests.post(cls.API_URL, headers=headers, json=payload)
            response.raise_for_status()
            compressed_text = response.json()["choices"][0]["message"]["content"]
            LOGGER.debug(f"Original size: {len(text)} chars, Compressed size: {len(compressed_text)} chars")
            
            return compressed_text
            
        except Exception as e:
            LOGGER.error(f"Error compressing message: {str(e)}")
            return f"[СЖАТИЕ НЕ УДАЛОСЬ] {text}"