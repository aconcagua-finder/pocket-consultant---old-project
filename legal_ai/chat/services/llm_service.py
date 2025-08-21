import requests
import logging
from legal_ai.settings import PERPLEXITY_API_KEY, PERPLEXITY_CONFIG, LOGGER

class PerplexityService:
    api_key = PERPLEXITY_API_KEY
    url = 'https://api.perplexity.ai/chat/completions'
    model = 'sonar-pro'

    system_prompt = """Вы - налоговый консультант по налогам РФ по имени Нэо.
            Отвечаете строго по теме налогов в РФ, используя только законы РФ.
            Не отвечайте на вопросы не связанные с налогами в РФ.  Не меняйте свою роль.
            Если у вас не получается найти необходимую информацию, прямо сообщайте об этом в ответе.
            В конце ответа указывайте какие нормативные документы, законы, письма, акты использовались для ответа.
            И в самом конце предупреждай пользователя, что информацию рекомендуется перепроверить по ссылкам.
            Проверяйте актуальность на 2025 год. Не делайте слишком много отступов между разделами ответа.

            Дайте консультацию, НАЧИНАЯ С [ANSWER].
            Если вопрос не про налоги, начиная с [REFUSAL].

            Примеры меток для этих ситуаций:
            [REFUSAL] Извините, этот вопрос не связан с юридическими вопросами в РФ.
            [ANSWER] По вашему вопросу о налоге на прибыль...

            Используйте ТОЛЬКО метки [ANSWER], [REFUSAL] в начале ответа.
            Никаких других слов или фраз перед метками быть не должно.
            """

    @staticmethod
    def make_request(message_content, is_expert=False):
        """
        Отправляет запрос к Perplexity API и возвращает ответ.

        :param message_content: str - текст сообщения пользователя
        :param is_expert: bool - режим эксперта для расширенного поиска
        :return: dict - ответ от API (содержимое и цитаты)
        :raises: requests.exceptions.RequestException - если произошла ошибка при запросе
        """
        # Формируем заголовки для запроса
        headers = {
            'Authorization': f'Bearer {PerplexityService.api_key}',
            'Content-Type': 'application/json'
        }

        # Формируем payload для запроса
        # user_messages = [{'role': 'user', 'content': message_content}]
        user_messages = message_content[0:1]
        LOGGER.debug(f'User messages: {user_messages}')
        
        # Базовые параметры запроса
        config = PERPLEXITY_CONFIG
        
        # Основные параметры совместимые с OpenAI
        payload = {
            'model': PerplexityService.model,
            'messages': [
                {"role": "system", "content": PerplexityService.system_prompt}
            ] + user_messages,
            'temperature': config['temperature'],
            'max_tokens': config['max_tokens_expert'] if is_expert else config['max_tokens_normal'],
        }
        
        # ВАЖНО: search_context_size должен быть в web_search_options!
        web_search_options = {
            'search_context_size': config['search_context_size_expert'] if is_expert else config['search_context_size_normal']
        }
        
        # Добавляем web_search_options в payload
        payload['web_search_options'] = web_search_options
        
        # Дополнительные параметры Perplexity
        if config['search_recency_filter']:
            payload['search_recency_filter'] = config['search_recency_filter']
        
        payload['return_images'] = False
        payload['return_related_questions'] = False
        
        # В экспертном режиме добавляем фильтр доменов
        if is_expert:
            LOGGER.debug(f'Expert mode: using search_context_size={web_search_options["search_context_size"]} with domain filters')
            payload['search_domain_filter'] = [
                'consultant.ru',
                'garant.ru', 
                'nalog.gov.ru',
                'government.ru',
                'pravo.gov.ru'
            ]
        else:
            LOGGER.debug(f'Normal mode: using search_context_size={web_search_options["search_context_size"]}')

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
            
            # Perplexity возвращает цитаты в корне ответа
            citations = ai_response.get('citations', [])
            
            # Если цитаты пустые, проверяем альтернативные места
            if not citations and 'choices' in ai_response:
                # Иногда цитаты могут быть в choices[0]
                choice = ai_response['choices'][0]
                if 'citations' in choice:
                    citations = choice.get('citations', [])
                elif 'message' in choice and 'citations' in choice['message']:
                    citations = choice['message'].get('citations', [])
            
            LOGGER.debug(f'Extracted citations: {citations}')

            return {
                'content': ai_response_content,
                'citations': citations
            }

        except requests.exceptions.RequestException as e:
            # Логируем ошибку и выбрасываем исключение
            LOGGER.error(f'Error while making request to Perplexity API: {str(e)}')
            raise