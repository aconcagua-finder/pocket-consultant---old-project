import os

from celery import Celery


# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'legal_ai.settings')

app = Celery('legal_ai')

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
# - namespace='CELERY' means all celery-related configuration keys
#   should have a `CELERY_` prefix.
#app.config_from_object('django.conf:settings', namespace='CELERY')
app.config_from_object('legal_ai.celeryconfig', namespace='CELERY')

app.conf.update(
    result_expires=1200,  # Время жизни результатов задач
    task_track_started=True,  # Отслеживание начала задач
)
# Load task modules from all registered Django apps.
# Используем lambda для получения installed_apps из settings
from django.conf import settings
app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)

# Явно импортируем задачи
app.autodiscover_tasks(['legal_ai', 'legal_ai.chat'])


@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
