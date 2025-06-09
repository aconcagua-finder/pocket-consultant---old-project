import datetime
import hashlib
import json
import time
import random
import redis
import pytz

from celery import shared_task, chord
from django.core.cache import cache

from legal_ai.payments.services.yookassa_service import YookassaService
from legal_ai.payments.models import Payment, Tariff
from django.utils import timezone
from legal_ai.chat.services.llm_service import LLMService
from legal_ai.chat.models import Message

from legal_ai.settings import LOGGER
from legal_ai.users.models import User
#from setuptools import names



# @shared_task(queue='notificator_priority')
# def check_tariffs_expiry():
#     users_with_tariffs = BotUsersService.get_bot_users_with_expiring_tariffs(expire_after_days=14)
#     if not users_with_tariffs:
#         return
#     BotUsersService.notify_users_about_tariff_expire(users_with_tariffs)


@shared_task(name='set_basic_tariff_for_users_with_expiring_tariff', queue='notificator_priority')
def set_basic_tariff_for_users_with_expiring_tariff():
    """
    Устанавливает базовый тариф для пользователей с истекающим тарифом.

    Эта задача выполняется асинхронно и находит всех пользователей, у которых срок действия текущего тарифа истекает
    (с учетом, что `expire_after_days` равно 0). Для каждого такого пользователя вызывается задача
    `set_basic_tariff_for_user_with_expiring_tariff` для установки базового тарифа.

    Процесс выполнения:
    1. Получает список пользователей с истекающим тарифом с помощью метода `get_bot_users_with_expiring_tariffs`.
    2. Если таких пользователей нет, завершает выполнение.
    3. Для каждого пользователя в списке создает задачу установки базового тарифа.

    Используемые методы:
    - BotUsersService.get_bot_users_with_expiring_tariffs(expire_after_days=0): Возвращает список пользователей
      с истекающим тарифом.
    - set_basic_tariff_for_user_with_expiring_tariff.delay(user): Создает асинхронную задачу для установки базового тарифа
      для каждого пользователя.

    Примечание:
    Задача размещена в очереди с высоким приоритетом 'notificator_priority' для обеспечения своевременного выполнения.
    """
    today = timezone.now().date()
    users_with_expiring_tariffs = User.objects.filter(tariff_expire_date=today)
    if not users_with_expiring_tariffs:
        return
    for user in users_with_expiring_tariffs:
        set_freemium_tariff_for_user_with_expiring_tariff.delay(user)


@shared_task(name='set_freemium_tariff_for_user_with_expiring_tariff', queue='high_priority')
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
        user.tariff = tariff
        user.save()
    except Exception as e:
        LOGGER.error(f"Ошибка при установке базового тарифа для пользователя {user}: {e}")



@shared_task(name='check_payment_status', queue='high_priority')
def check_payment_status(payment_id):
    payment = Payment.objects.get(yookassa_payment_id=payment_id)
    yookassa_service = YookassaService()
    payment_data = yookassa_service.get_payment_status(payment_id=payment.yookassa_payment_id)

    if payment_data['id'] == payment.yookassa_payment_id:
        payment.status = payment_data['status']
        payment.save()

    if payment.status == 'succeeded':
        user = payment.user
        new_tariff = Tariff.objects.get(name=payment.tariff.name)
        user.tariff_start_date = timezone.now()
        user.tariff = new_tariff
        user.tariff_change_date = timezone.now()
        days_count = 365 if payment.payment_period == 'yearly' else 30
        user.tariff_expiration_date = user.tariff_start_date + datetime.timedelta(days=days_count)
        user.save()

@shared_task(name='check_recent_payments', queue='high_priority')
def check_recent_payments():
    # Получаем все платежи за последние 15 минут
    time_threshold = timezone.now() - datetime.timedelta(minutes=15)
    recent_payments = Payment.objects.filter(created_at__gte=time_threshold)
    yookassa_service = YookassaService()
    for payment in recent_payments:
        try:
            # Получаем текущий статус платежа из YooKassa
            payment_data = yookassa_service.get_payment_status(payment_id=payment.yookassa_payment_id)

            # Если статус изменился, обновляем его
            if payment.status != payment_data['status']:
                payment.status = payment_data['status']
                payment.save()
                LOGGER.debug(f"Payment {payment.id} updated to status: {payment.status}")
                if payment.status == 'succeeded':
                    user = payment.user
                    new_tariff = Tariff.objects.get(name=payment.tariff.name)
                    user.tariff_start_date = timezone.now()
                    user.tariff = new_tariff
                    user.tariff_change_date = timezone.now()
                    days_count = 365 if payment.payment_period == 'yearly' else 30
                    user.tariff_expiration_date = user.tariff_start_date + datetime.timedelta(days=days_count)
                    user.save()
        except Exception as e:
            LOGGER.debug(f"Error processing payment {payment.id}: {e}")


@shared_task(name='cleanup_expired_unpaid_payments', queue='low_priority')
def cleanup_expired_unpaid_payments():
    yookassa_service = YookassaService()
    yookassa_service.cleanup_expired_unpaid_payments()

@shared_task(name='compress_ai_message', queue='low_priority')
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