import requests
import json
import logging
from legal_ai.settings import PERPLEXITY_API_KEY, OPENAI_API_KEY, LOGGER
from typing import Dict, List, Any, Tuple
from .prompts import VALIDATION_PROMPT, CLARIFICATION_PROMPT, SYSTEM_PROMPT, PROMPT_COMPRESSION

class QuestionValidator:
    """
    Класс для проверки вопроса на соответствие тематике налогов РФ
    и оценки уровня конкретности вопроса по шкале от 0 до 100.
    """
    API_URL = "https://api.openai.com/v1/chat/completions"
    API_KEY = OPENAI_API_KEY
    MODEL = "gpt-4.1-mini"

    @classmethod
    def validate_question(cls, question_text: str) -> Dict[str, Any]:
        """
        Проверяет вопрос на соответствие тематике налогов и оценивает его ясность
        
        :param question_text: текст вопроса
        :return: словарь с результатом анализа {should_answer: bool, clarity_confidence: int}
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
            
            # Парсим JSON из ответа
            analysis_json = json.loads(analysis_text)
            return {
                "should_answer": analysis_json.get("should_answer", True),
                "clarity_confidence": analysis_json.get("clarity_confidence", 0)
            }
            
        except Exception as e:
            LOGGER.error(f"Ошибка при валидации вопроса: {str(e)}")
            # Возвращаем стандартный результат в случае ошибки
            return {
                "should_answer": True,
                "clarity_confidence": 0
            }


class ClarificationGenerator:
    """
    Класс для генерации уточняющих вопросов на основе
    исходного вопроса пользователя и уровня ясности.
    """
    API_URL = "https://api.openai.com/v1/chat/completions"
    API_KEY = OPENAI_API_KEY
    MODEL = "gpt-4.1-mini"

    @classmethod
    def generate_clarifying_questions(cls, question_text: str, clarity_confidence: int) -> List[str]:
        """
        Генерирует список уточняющих вопросов
        
        :param question_text: исходный вопрос пользователя
        :param clarity_confidence: уровень ясности вопроса (0-100)
        :return: список уточняющих вопросов
        """
        try:
            headers = {
                "Authorization": f"Bearer {cls.API_KEY}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": cls.MODEL,
                "messages": [
                    {"role": "system", "content": CLARIFICATION_PROMPT},
                    {"role": "user", "content": f"Вопрос: \"{question_text}\"\nclarity_confidence: {clarity_confidence}"}
                ],
                "temperature": 0.6  # Более высокая температура для разнообразия вопросов
            }
            
            response = requests.post(cls.API_URL, headers=headers, json=payload)
            response.raise_for_status()
            
            response_data = response.json()
            questions_text = response_data["choices"][0]["message"]["content"]
            
            # Парсим JSON из ответа
            questions_json = json.loads(questions_text)
            return questions_json.get("clarifying_questions", [])
            
        except Exception as e:
            LOGGER.error(f"Ошибка при генерации уточняющих вопросов: {str(e)}")
            # Возвращаем стандартные вопросы в случае ошибки
            return [
                "Уточните, пожалуйста, о каком типе налогоплательщика идет речь (физлицо, ИП, ООО)?",
                "Какой период налогообложения вас интересует?",
                "Какой регион РФ вас интересует?"
            ]


class PerplexityService:
    """
    Класс для взаимодействия с Perplexity API
    """
    api_key = PERPLEXITY_API_KEY
    url = 'https://api.perplexity.ai/chat/completions'
    model = 'sonar-pro'
    system_prompt = SYSTEM_PROMPT

    @staticmethod
    def make_request(message_content: str, clarifications: List[Tuple[str, str]] = None) -> Dict[str, Any]:
        """
        Отправляет запрос к Perplexity API и возвращает ответ.

        :param message_content: str - текст основного вопроса пользователя
        :param clarifications: List[Tuple[str, str]] - список пар (вопрос, ответ) с уточнениями
        :return: dict - ответ от API (содержимое и цитаты)
        :raises: requests.exceptions.RequestException - если произошла ошибка при запросе
        """
        # Формируем заголовки для запроса
        headers = {
            'Authorization': f'Bearer {PerplexityService.api_key}',
            'Content-Type': 'application/json'
        }

        # Формируем текст сообщения с учетом уточнений
        full_message = message_content
        
        if clarifications and len(clarifications) > 0:
            full_message += "\n\nДополнительная информация:"
            for question, answer in clarifications:
                full_message += f"\n- {question} {answer}"

        # Формируем payload для запроса
        user_messages = [{'role': 'user', 'content': full_message}]
        payload = {
            'model': PerplexityService.model,
            'messages': [
                {"role": "system", "content": PerplexityService.system_prompt}
            ] + user_messages,
        }

        # Логируем payload для отладки
        LOGGER.debug(f'Payload for Perplexity API: {payload}')

        try:
            # Отправляем POST-запрос к Perplexity API
            response = requests.post(
                PerplexityService.url,
                headers=headers,
                json=payload
            )
            response.raise_for_status()  # Проверяем статус ответа

            # Парсим JSON-ответ
            ai_response = response.json()

            # Логируем ответ от API
            LOGGER.debug(f'Response from Perplexity API: {ai_response}')

            # Извлекаем содержимое ответа и цитаты
            ai_response_content = ai_response['choices'][0]['message']['content']
            citations = ai_response.get('citations', [])

            return {
                'content': ai_response_content,
                'citations': citations
            }

        except requests.exceptions.RequestException as e:
            # Логируем ошибку и выбрасываем исключение
            LOGGER.error(f'Error while making request to Perplexity API: {str(e)}')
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