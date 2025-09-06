import datetime
import uuid

from celery import shared_task
from datetime import timedelta
from legal_ai.payments.services.yookassa_service import YookassaService
from legal_ai.payments.models import Payment, Tariff
from django.utils import timezone
from django.db import transaction
from legal_ai.chat.services.llm_service import LLMService
from legal_ai.chat.models import Message

from legal_ai.settings import LOGGER
from legal_ai.users.models import User


@shared_task(name='set_freemium_tariff_for_user_with_expiring_tariff', queue='high_priority', max_retries=3, autoretry_for=(Exception,))
def set_freemium_tariff_for_user_with_expiring_tariff(user):
    """
    Устанавливает базовый тариф для пользователя с истекающим тарифом.

    Эта задача выполняется асинхронно и предназначена для установки базового тарифа "Basic" пользователю,
    у которого истек срок действия текущего тарифа. После установки тарифа пользователю отправляется уведомление в Telegram.

    Аргументы:
    - bot_user: объект пользователя, для которого нужно установить базовый тариф. Ожидается, что объект содержит атрибуты,
      необходимые для идентификации пользователя в системе (например, `tlg_id` для Telegram).

    Процесс выполнения:
    1. Используется метод `set_user_tariff_by_name` из сервиса `BotUsersService` для установки тарифа "Basic" сроком на 365 дней.
    2. Пользователю отправляется сообщение в Telegram с уведомлением об изменении тарифа с помощью функции `send_message_by_bot`.
    3. Если во время выполнения возникнет ошибка, она будет записана в лог с подробной информацией о пользователе и исключении.

    Используемые методы:
    - BotUsersService.set_user_tariff_by_name(bot_user, tariff_name="Basic", tariff_duration_period_in_days=365):
      Устанавливает пользователю базовый тариф "Basic" на срок 365 дней.
    - send_message_by_bot(chat_id, text, disable_notification, reply_markup): Отправляет сообщение в Telegram пользователю.

    Логирование:
    - В случае ошибки она будет записана в лог с указанием идентификатора пользователя (tlg_id) и текстом исключения.

    Примечание:
    Задача размещена в очереди с высоким приоритетом 'notificator_priority' для своевременного выполнения.
    """
    try:
        tariff = Tariff.objects.get(name="Freemium")
        user.base_query_quantity = tariff.query_limit
        user.tariff = tariff
        user.tariff_change_date = timezone.now()
        user.tariff_expiration_date = timezone.now() + timedelta(days=30)
        user.save()
    except Exception as e:
        LOGGER.error(f"Ошибка при установке базового тарифа для пользователя {user}: {e}")


@shared_task(name='check_payment_status', queue='high_priority', max_retries=3, autoretry_for=(Exception,))
def check_payment_status(payment_id):
    try:
        # Получаем объект платежа
        payment = Payment.objects.get(yookassa_payment_id=payment_id)
    except Payment.DoesNotExist:
        LOGGER.error(f"Платеж с ID {payment_id} не найден.")
        return

    try:
        # Получаем статус платежа из YooKassa
        yookassa_service = YookassaService()
        payment_data = yookassa_service.get_payment_status(payment_id=payment.yookassa_payment_id)

        # Проверяем соответствие ID платежа
        if payment_data['id'] != payment.yookassa_payment_id:
            LOGGER.error(f"ID платежа не совпадает: ожидалось {payment.yookassa_payment_id}, получено {payment_data['id']}.")
            return

        # Обновляем статус только если он изменился
        if payment.status != payment_data['status']:
            payment.status = payment_data['status']
            payment.save()

            # Если платеж успешно завершен впервые
            if payment_data['status'] == 'succeeded':
                user = payment.user
                new_tariff = Tariff.objects.get(name=payment.tariff.name)
                set_user_tariff(new_tariff, payment, user)

    except Exception as e:
        LOGGER.error(f"Ошибка при проверке статуса платежа {payment_id}: {str(e)}")


def set_user_tariff(new_tariff, payment, user):
    # Обновляем данные пользователя
    user.tariff_start_date = timezone.now()
    user.tariff = new_tariff
    user.base_query_quantity = new_tariff.query_limit
    user.tariff_change_date = timezone.now()
    days_count = 365 if payment.payment_period == 'yearly' else 30
    user.tariff_expiration_date = user.tariff_start_date + timedelta(days=days_count)
    user.save()
    LOGGER.info(f"Тариф пользователя {user.id} успешно обновлен до {new_tariff.name}.")


@shared_task(name='legal_ai.tasks.check_recent_payments', queue='high_priority', max_retries=3, autoretry_for=(Exception,))
def check_recent_payments():
    # Получаем все платежи за последние 15 минут
    time_threshold = timezone.now() - datetime.timedelta(minutes=15)
    recent_payments = Payment.objects.filter(created_at__gte=time_threshold, status='pending')
    yookassa_service = YookassaService()
    LOGGER.debug("Запущена задача для проверки последних платежей")
    for payment in recent_payments:
        try:
            # Получаем текущий статус платежа из YooKassa
            payment_data = yookassa_service.get_payment_status(payment_id=payment.yookassa_payment_id)
            LOGGER.debug(payment_data)
            # Если статус изменился, обновляем его
            if payment.status != payment_data['status']:
                payment.status = payment_data['status']
                payment.save()
                LOGGER.debug(f"Payment {payment.id} updated to status: {payment.status}")
                if payment.status == 'succeeded':
                    user = payment.user
                    new_tariff = Tariff.objects.get(name=payment.tariff.name)
                    set_user_tariff(new_tariff, payment, user)
        except Exception as e:
            LOGGER.debug(f"Error processing payment {payment.id}: {e}")


@shared_task(name='legal_ai.tasks.cleanup_expired_unpaid_payments', queue='medium_priority', max_retries=3, autoretry_for=(Exception,))
def cleanup_expired_unpaid_payments():
    yookassa_service = YookassaService()
    yookassa_service.cleanup_expired_unpaid_payments()



# @shared_task(name='legal_ai.tasks.set_basic_tariff_for_users_with_expiring_tariff', queue='notificator_priority', max_retries=3, autoretry_for=(Exception,))
# def set_basic_tariff_for_users_with_expiring_tariff():
#     """
#     Устанавливает базовый тариф для пользователей с истекающим тарифом.
#     Если у пользователя включено автопродление, создает рекуррентный платеж.
#     """
#     today = timezone.now().date()
#     users_with_expiring_tariffs = User.objects.filter(tariff_expiration_date=today)
#
#     if not users_with_expiring_tariffs.exists():
#         LOGGER.info("Нет пользователей с истекающим тарифом.")
#         return
#
#     for user in users_with_expiring_tariffs:
#         try:
#             # Проверяем, включено ли автопродление и сохранен ли метод оплаты
#             if user.save_payment_method and user.payment_method:
#                 # Создаем рекуррентный платеж
#                 current_tariff = user.tariff
#                 if current_tariff.name != "Freemium":
#                     yookassa_service = YookassaService()
#                     amount = current_tariff.price_per_month
#                     payment_data = yookassa_service.create_payment(
#                         amount=amount,  # Цена тарифа
#                         currency='RUB',
#                         idempotence_key=uuid.uuid4(),
#                         description=f'Оплата за месячную подписку на сервис Карманный консультант, тариф: {current_tariff.name}',
#                         return_url=None,
#                         user_email=user.email,
#                         save_payment_method=user.save_payment_method,
#                         payment_method_id=user.payment_method,
#                     )
#
#                     # Создаем запись о платеже в базе данных
#                     Payment.objects.create(
#                         user=user,
#                         tariff=current_tariff,
#                         amount=amount,  # Цена тарифа
#                         status=payment_data.get('status'),  # Статус платежа из YooKassa
#                         yookassa_payment_id=payment_data.get('id'),  # ID платежа в YooKassa
#                         confirmation_url=payment_data.get('confirmation_url'),
#                         payment_period='monthly'  # Период оплаты
#                     )
#
#                     # Обновляем данные пользователя
#                     user.tariff_start_date = timezone.now()
#                     user.tariff_expiration_date = timezone.now() + timedelta(days=30)
#                     user.save()
#                     LOGGER.info(f"Рекуррентный платеж успешно создан для пользователя {user.id}.")
#             else:
#                 # Если автопродление отключено, устанавливаем базовый тариф
#                 set_freemium_tariff_for_user_with_expiring_tariff.delay(user.id)
#                 LOGGER.info(f"Базовый тариф установлен для пользователя {user.id}, так как автопродление отключено.")
#
#         except Exception as e:
#             LOGGER.error(f"Ошибка при обработке пользователя {user.id}: {str(e)}")

@shared_task(
    name='legal_ai.tasks.set_basic_tariff_for_users_with_expiring_tariff',
    queue='notificator_priority',
    max_retries=3,
    autoretry_for=(Exception,)
)
def set_basic_tariff_for_users_with_expiring_tariff():
    today = timezone.now().date()
    users = User.objects.filter(tariff_expiration_date=today).select_related('tariff')

    if not users.exists():
        LOGGER.info("Нет пользователей с истекающим тарифом.")
        return

    for user in users:
        try:
            process_user_payment_or_set_freemium(user)
        except Exception as e:
            LOGGER.error(f"Ошибка при обработке пользователя {user.id}: {str(e)}")


def process_user_payment_or_set_freemium(user):
    if user.save_payment_method and user.payment_method:
        with transaction.atomic():
            yookassa_service = YookassaService()
            current_tariff = user.tariff
            if current_tariff.name != "Freemium":
                amount = current_tariff.price_per_month
                try:
                    payment_data = yookassa_service.create_payment(
                        amount=amount,
                        currency='RUB',
                        idempotence_key=uuid.uuid4(),
                        description=f'Оплата за месячную подписку на сервис Карманный консультант, тариф: {current_tariff.name}',
                        return_url=None,
                        user_email=user.email,
                        save_payment_method=user.save_payment_method,
                        payment_method_id=user.payment_method,
                    )

                    Payment.objects.create(
                        user=user,
                        tariff=current_tariff,
                        amount=amount,
                        status=payment_data.get('status'),
                        yookassa_payment_id=payment_data.get('id'),
                        confirmation_url=payment_data.get('confirmation_url'),
                        payment_period='monthly'
                    )

                    user.tariff_start_date = timezone.now()
                    user.tariff_expiration_date = timezone.now() + timezone.timedelta(days=30)
                    user.save(update_fields=['tariff_start_date', 'tariff_expiration_date'])

                    LOGGER.info(f"Рекуррентный платеж успешно создан для пользователя {user.id}.")
                except Exception as e:
                    LOGGER.error(f'Ошибка при создании платежа: {e}')
    else:
        # from legal_ai.tasks import set_freemium_tariff_for_user_with_expiring_tariff
        set_freemium_tariff_for_user_with_expiring_tariff.delay(user.id)
        LOGGER.info(f"Базовый тариф установлен для пользователя {user.id}, так как автопродление отключено.")





@shared_task(
    name='legal_ai.tasks.refresh_monthly_query_limits',
    queue='high_priority',
    max_retries=3,
    autoretry_for=(Exception,)
)
def refresh_monthly_query_limits():
    """
    Обновляет лимиты запросов для всех активных пользователей каждый месяц.
    Запускается каждый день в 00:00 и проверяет, прошел ли месяц с начала тарифа.
    """
    today = timezone.now()
    
    # Получаем пользователей с активными тарифами
    users = User.objects.filter(
        tariff_expiration_date__gte=today
    ).exclude(
        tariff__name='Freemium'  # Базовый тариф обновляется при истечении
    ).select_related('tariff')
    
    updated_count = 0
    
    for user in users:
        try:
            # Проверяем, прошел ли месяц с начала тарифа
            if user.tariff_start_date:
                # Вычисляем, сколько полных месяцев прошло
                months_passed = (today.year - user.tariff_start_date.year) * 12 + (today.month - user.tariff_start_date.month)
                
                # Вычисляем дату последнего обновления (начало текущего периода)
                last_refresh_month = user.tariff_start_date.month + (months_passed % 12)
                last_refresh_year = user.tariff_start_date.year + (months_passed // 12)
                
                # Корректируем месяц если он больше 12
                if last_refresh_month > 12:
                    last_refresh_month -= 12
                    last_refresh_year += 1
                
                # Создаем дату последнего обновления
                last_refresh_date = user.tariff_start_date.replace(
                    year=last_refresh_year,
                    month=last_refresh_month
                )
                
                # Если прошел месяц с последнего обновления
                if today >= last_refresh_date + timedelta(days=30):
                    # Обновляем лимиты
                    user.base_query_quantity = user.tariff.query_limit
                    user.save(update_fields=['base_query_quantity'])
                    updated_count += 1
                    LOGGER.info(f"Обновлены лимиты для пользователя {user.id}: {user.tariff.query_limit} запросов")
                    
        except Exception as e:
            LOGGER.error(f"Ошибка при обновлении лимитов для пользователя {user.id}: {str(e)}")
    
    LOGGER.info(f"Задача обновления лимитов завершена. Обновлено пользователей: {updated_count}")
    return updated_count


@shared_task(name='compress_ai_message', queue='low_priority', max_retries=3, autoretry_for=(Exception,))
def compress_ai_message(message_id):
    """
    Асинхронное сжатие сообщения AI и обновление записи в базе данных.
    """
    try:
        # Получаем сообщение из БД
        message = Message.objects.get(id=message_id)
        
        # Проверяем, что это сообщение от AI и еще не было сжато
        if not message.is_user and message.content_compressed is None:
            LOGGER.info(f"Compressing message {message_id}")
            
            # Сжимаем содержимое
            compressed_content = LLMService.compress_message(message.content)
            
            # Обновляем запись в БД
            message.content_compressed = compressed_content
            message.save(update_fields=['content_compressed'])
            
            LOGGER.info(f"Message {message_id} compressed successfully: original {len(message.content)} chars, compressed {len(compressed_content)} chars")
            return True
        
        return False
    except Exception as e:
        LOGGER.error(f"Error in compress_ai_message task for message {message_id}: {str(e)}")
        return False