from kombu import Exchange, Queue
from pathlib import Path
import environ
import sys
from celery.schedules import crontab


env = environ.Env(
    # set casting, default value
    DEBUG=bool,  # Для переменной DEBUG указываем тип данных, когда достаём из .env
    REDIS_HOST=str,
    REDIS_PORT=str,
    RABBITMQ_USER=str,
    RABBITMQ_PASSWORD=str,

)

BASE_DIR = Path(__file__).resolve().parent.parent
environ.Env.read_env(BASE_DIR / '.env')

# Celery settings
REDIS_HOST = env('REDIS_HOST')
REDIS_PORT = env('REDIS_PORT')
RABBITMQ_USER = env('RABBITMQ_USER')
RABBITMQ_PASSWORD = env('RABBITMQ_PASSWORD')

CELERY_BROKER_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}"
#CELERY_BROKER_URL = f'pyamqp://{RABBITMQ_USER}:{RABBITMQ_PASSWORD}@rabbitmq//'
CELERY_RESULT_BACKEND = f"redis://{REDIS_HOST}:{REDIS_PORT}"  # Это адрес бэкэнда результатов (тоже у нас Redis)
CELERY_TIMEZONE = "Europe/Moscow"  # Временная зона для Celery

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
    }
}

# # Определение очередей
CELERY_TASK_QUEUES = (
    Queue('medium_priority', Exchange('medium_priority'), routing_key='medium_priority'),
    Queue('high_priority', Exchange('high_priority'), routing_key='high_priority'),
    Queue('low_priority', Exchange('low_priority'), routing_key='low_priority'),
    Queue('notificator_priority', Exchange('notificator_priority'), routing_key='notificator_priority'),
)
#

# По умолчанию все задачи отправляются в очередь 'default'
CELERY_TASK_DEFAULT_QUEUE = 'medium_priority'
CELERY_TASK_DEFAULT_EXCHANGE = 'medium_priority'
CELERY_TASK_DEFAULT_ROUTING_KEY = 'medium_priority'
