import os
from kombu import Exchange, Queue
from pathlib import Path
import sys
from celery.schedules import crontab
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
REDIS_PORT = os.getenv('REDIS_PORT', '6379')
RABBITMQ_USER = os.getenv('RABBITMQ_USER', 'test')
RABBITMQ_PASSWORD = os.getenv('RABBITMQ_PASSWORD', 'test')

#CELERY_BROKER_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}"
CELERY_BROKER_URL = f'pyamqp://{RABBITMQ_USER}:{RABBITMQ_PASSWORD}@rabbitmq//'
CELERY_RESULT_BACKEND = f"redis://{REDIS_HOST}:{REDIS_PORT}"
CELERY_TIMEZONE = "Europe/Moscow"

if 'test' in sys.argv:
    CELERY_TASK_ALWAYS_EAGER = True
    CELERY_BROKER_BACKEND = 'memory'

CELERY_BEAT_SCHEDULE = {
    'check_recent_payments': {
        'task': 'legal_ai.tasks.check_recent_payments',
        'schedule': 60.0,  # Каждые 60 секунд
        'options': {'queue': 'medium_priority'},
    },
    'cleanup_expired_unpaid_payments': {
        'task': 'legal_ai.tasks.cleanup_expired_unpaid_payments',
        'schedule': crontab(day_of_week='sunday', hour=0, minute=0),  # Еженедельно по воскресеньям
        'options': {'queue': 'medium_priority'},
    },
    'set_basic_tariff_for_users_with_expiring_tariff': {
        'task': 'legal_ai.tasks.set_basic_tariff_for_users_with_expiring_tariff',
        'schedule': crontab(hour=23, minute=50),
        'options': {'queue': 'high_priority'}
    },
    'refresh_monthly_query_limits': {
        'task': 'legal_ai.tasks.refresh_monthly_query_limits',
        'schedule': crontab(hour=0, minute=0),  # Каждый день в полночь
        'options': {'queue': 'high_priority'}
    }
}

# Определение очередей
CELERY_TASK_QUEUES = (
    Queue('medium_priority', Exchange('medium_priority'), routing_key='medium_priority'),
    Queue('high_priority', Exchange('high_priority'), routing_key='high_priority'),
    Queue('low_priority', Exchange('low_priority'), routing_key='low_priority'),
    Queue('notificator_priority', Exchange('notificator_priority'), routing_key='notificator_priority'),
)

# По умолчанию все задачи отправляются в очередь 'default'
CELERY_TASK_DEFAULT_QUEUE = 'medium_priority'
CELERY_TASK_DEFAULT_EXCHANGE = 'medium_priority'
CELERY_TASK_DEFAULT_ROUTING_KEY = 'medium_priority'