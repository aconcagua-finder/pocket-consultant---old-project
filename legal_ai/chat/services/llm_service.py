import requests
import json
from legal_ai.settings import PERPLEXITY_API_KEY, LOGGER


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
            [REFUSAL] Извините, это не вопрос по налогам РФ.
            [ANSWER] По вашему вопросу о налоге на прибыль...

            Используйте ТОЛЬКО метки [ANSWER], [REFUSAL] в начале ответа.
            Никаких других слов или фраз перед метками быть не должно.
            """

    @staticmethod
    def make_request(message_content):

        headers = {
            'Authorization': f'Bearer {PerplexityService.api_key}',
            'Content-Type': 'application/json'
        }
        user_messages = [{'role': 'user', 'content': message_content}]
        payload = {
            'model': 'sonar-pro',
                        "messages": [{
                "role": "system",
                "content": PerplexityService.system_prompt
            }] + user_messages,
        }
        response = requests.post(
                'https://api.perplexity.ai/chat/completions',
                headers=headers,
                json=payload
            )
        if response.status_code != 200:
            LOGGER.error(f'Error: {response.status_code}')
            return None
        return response.json()


