import json
import random
import requests
from typing import Optional, Dict, Any
from django.conf import settings
from legal_ai.chat.models_marketing import MarketingServiceCategory, MarketingAdDisplay
from legal_ai.settings import LOGGER


class MarketingClassifier:
    """Классификатор запросов для определения релевантной рекламы"""
    
    @classmethod
    def classify_query(cls, query_text: str) -> Optional[MarketingServiceCategory]:
        """
        Классифицирует запрос пользователя и возвращает подходящую категорию услуг
        """
        # Проверяем наличие API ключей
        if not hasattr(settings, 'OPENAI_API_KEY') or not settings.OPENAI_API_KEY:
            LOGGER.debug("OpenAI key not configured, skipping marketing classification")
            return None
        
        try:
            # Получаем все активные категории услуг
            active_categories = MarketingServiceCategory.objects.filter(is_active=True)
            
            if not active_categories.exists():
                LOGGER.debug("No active marketing categories found")
                return None
            
            # Формируем список категорий для классификации
            categories_list = []
            for cat in active_categories:
                categories_list.append({
                    "id": cat.id,
                    "name": cat.name,
                    "keywords": cat.keywords,
                    "domain": cat.get_domain_type_display()
                })
            
            # Промпт для классификации
            classification_prompt = f"""
            Ты - эксперт по классификации запросов для юридического консультанта.
            
            Проанализируй запрос пользователя и определи, подходит ли он под одну из следующих услуг компании "Центр Финансового Управления".
            
            Категории услуг:
            {json.dumps(categories_list, ensure_ascii=False, indent=2)}
            
            Запрос пользователя: "{query_text}"
            
            ВАЖНО: 
            - Если запрос НЕ связан напрямую с одной из перечисленных услуг, верни null
            - Если запрос релевантен услуге, верни ID категории
            - Учитывай ключевые слова категории для определения соответствия
            
            Верни ответ СТРОГО в формате JSON:
            {{
                "category_id": <ID категории или null>,
                "confidence": <уверенность от 0 до 1>
            }}
            """
            
            headers = {
                "Authorization": f"Bearer {settings.OPENAI_API_KEY}"
            }
            
            payload = {
                "model": "gpt-5-mini",
                "messages": [
                    {"role": "system", "content": classification_prompt},
                    {"role": "user", "content": query_text}
                ],
                "temperature": 0.3
            }
            
            response = requests.post(
                settings.OPENAI_PROXY_URL, 
                headers=headers, 
                json=payload
            )
            response.raise_for_status()
            
            if response.status_code == 200 and response.json().get('success'):
                result_text = response.json().get('answer')
                result = json.loads(result_text)
                
                category_id = result.get("category_id")
                confidence = result.get("confidence", 0)
                
                # Возвращаем категорию только если уверенность > 0.6
                if category_id and confidence > 0.6:
                    category = MarketingServiceCategory.objects.filter(
                        id=category_id, 
                        is_active=True
                    ).first()
                    
                    if category:
                        LOGGER.info(f"Marketing classification: matched category '{category.name}' with confidence {confidence}")
                        return category
                
                LOGGER.debug(f"Marketing classification: no match (confidence {confidence})")
                return None
            
        except Exception as e:
            LOGGER.error(f"Error in marketing classification: {str(e)}")
            return None
        
        return None


class MarketingService:
    """Сервис для внедрения кросс-маркетинга в ответы чата"""
    
    @staticmethod
    def should_insert_ad(user, conversation, message_content: str) -> bool:
        """
        Определяет, нужно ли вставлять рекламу в ответ
        """
        # Проверяем, можно ли показать рекламу пользователю (раз в день)
        if not MarketingAdDisplay.can_show_ad_to_user(user):
            LOGGER.debug(f"User {user.id} already saw ad in last 24 hours")
            return False
        
        # Проверяем, была ли уже реклама в этом диалоге
        if MarketingAdDisplay.has_ad_in_conversation(conversation):
            LOGGER.debug(f"Conversation {conversation.id} already has ad")
            return False
        
        # Проверяем количество сообщений в диалоге (только после первого обмена)
        message_count = conversation.messages.count()
        if message_count < 2:  # Минимум 1 пара user-assistant сообщений
            LOGGER.debug(f"Conversation {conversation.id} has only {message_count} messages")
            return False
        
        return True
    
    @staticmethod
    def generate_ad_text(category: MarketingServiceCategory, display_type: str = None) -> str:
        """
        Генерирует текст рекламной вставки
        """
        if not display_type:
            display_type = random.choice(['recommendation', 'users_also'])
        
        # Базовый текст в зависимости от типа
        if display_type == 'recommendation':
            ad_text = f'\n\n---\n\nПо вашему запросу я могу рекомендовать услугу компании "Центр Финансового Управления" - [{category.service_title}]({category.service_url})'
        else:
            ad_text = f'\n\n---\n\nПользователи, которых интересовал аналогичный вопрос, обращались в компанию "Центр Финансового Управления" за услугой [{category.service_title}]({category.service_url})'
        
        # Добавляем промокод для специальных категорий
        if category.has_promo and category.promo_text:
            ad_text = f'\n\n---\n\n{category.promo_text}'
        
        return ad_text
    
    @staticmethod
    def process_message_with_marketing(
        user, 
        conversation, 
        message, 
        ai_response_content: str,
        user_query: str
    ) -> str:
        """
        Обрабатывает сообщение и добавляет рекламу при необходимости
        
        Returns:
            Модифицированный контент с рекламой или оригинальный контент
        """
        try:
            # Проверяем, нужно ли вставлять рекламу
            if not MarketingService.should_insert_ad(user, conversation, user_query):
                return ai_response_content
            
            # Классифицируем запрос
            category = MarketingClassifier.classify_query(user_query)
            
            if not category:
                LOGGER.debug("No relevant marketing category found for query")
                return ai_response_content
            
            # Выбираем тип отображения
            display_type = random.choice(['recommendation', 'users_also'])
            
            # Генерируем рекламный текст
            ad_text = MarketingService.generate_ad_text(category, display_type)
            
            # Добавляем рекламу в конец сообщения
            modified_content = ai_response_content + ad_text
            
            # Записываем показ рекламы
            MarketingAdDisplay.objects.create(
                user=user,
                conversation=conversation,
                message=message,
                service_category=category,
                display_type=display_type
            )
            
            LOGGER.info(f"Marketing ad inserted for user {user.id} in conversation {conversation.id}: {category.name}")
            
            return modified_content
            
        except Exception as e:
            LOGGER.error(f"Error processing marketing: {str(e)}")
            # В случае ошибки возвращаем оригинальный контент
            return ai_response_content
    
    @staticmethod
    def track_click(user, ad_id: int):
        """
        Отслеживает клик по рекламе
        """
        try:
            ad_display = MarketingAdDisplay.objects.filter(
                id=ad_id,
                user=user
            ).first()
            
            if ad_display and not ad_display.clicked:
                ad_display.clicked = True
                ad_display.clicked_at = timezone.now()
                ad_display.save()
                
                LOGGER.info(f"Marketing click tracked for ad {ad_id} by user {user.id}")
                
        except Exception as e:
            LOGGER.error(f"Error tracking marketing click: {str(e)}")