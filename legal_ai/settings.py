import os
import environ
import sys
import loguru
from pathlib import Path
from dotenv import load_dotenv
from datetime import timedelta

# Загрузка переменных окружения
load_dotenv()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'django-insecure-your-secret-key-here')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'crispy_forms',
    'crispy_bootstrap5',
    'corsheaders',

    'legal_ai.analytics',
    'legal_ai.api',
    'legal_ai.core',
    'legal_ai.users',
    'legal_ai.chat',
    'legal_ai.feedback',
    'legal_ai.payments',

    'rest_framework',
    'rest_framework_simplejwt',
    'drf_spectacular',
    'drf_spectacular_sidecar',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'legal_ai.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'legal_ai.wsgi.application'

# Database
# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.sqlite3',
#         'NAME': BASE_DIR / 'db.sqlite3',
#     }
# }

env = environ.Env(
    # set casting, default value
    DEBUG=(bool),     # Для переменной DEBUG указываем тип данных, когда достаём из .env
    POSTGRES_DB=(str),
    POSTGRES_USER=(str),
    POSTGRES_PASSWORD=(str),
    DATABASE_HOST=(str),
    DATABASE_PORT=(int),
    BASE_URL=(str),
    EVIRONMENT=(str),
    YOOKASSA_SECRET_KEY=str,
    YOOKASSA_SHOP_ID=str,
    EMAIL_BACKEND=str,
    EMAIL_HOST=str,  # Например, smtp.gmail.com
    EMAIL_PORT=int,
    EMAIL_USE_TLS=bool,
    EMAIL_HOST_USER=str,
    EMAIL_HOST_PASSWORD=str,
    DEFAULT_FROM_EMAIL=str,
    RABBITMQ_USER=str,
    RABBITMQ_PASSWORD=str,
)

ENVIRONMENT = env('ENVIRONMENT')

BASE_URL = env('BASE_URL')


if ENVIRONMENT == 'local':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',  # Путь к файлу базы данных
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql_psycopg2',
            'NAME': env('POSTGRES_DB'),
            'USER': env('POSTGRES_USER'),
            'PASSWORD': env('POSTGRES_PASSWORD'),
            'HOST': env('DATABASE_HOST'),
            'PORT': env('DATABASE_PORT'),
        }
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'ru-ru'
TIME_ZONE = 'Europe/Moscow'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Crispy Forms
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"

# Authentication
LOGIN_URL = 'users:login'
LOGIN_REDIRECT_URL = 'chat:chat'
LOGOUT_REDIRECT_URL = 'core:landing'

# Custom user model
AUTH_USER_MODEL = 'users.User'

# Perplexity API/OpenAI API
PERPLEXITY_API_KEY = os.getenv('PERPLEXITY_API_KEY')

# Perplexity API Configuration
PERPLEXITY_CONFIG = {
    'search_context_size_expert': os.getenv('PERPLEXITY_SEARCH_CONTEXT_EXPERT', 'high'),
    'search_context_size_normal': os.getenv('PERPLEXITY_SEARCH_CONTEXT_NORMAL', 'high'),
    'search_recency_filter': os.getenv('PERPLEXITY_SEARCH_RECENCY', 'year'),
    'temperature': float(os.getenv('PERPLEXITY_TEMPERATURE', '0.2')),
    'max_tokens_expert': int(os.getenv('PERPLEXITY_MAX_TOKENS_EXPERT', '16000')),
    'max_tokens_normal': int(os.getenv('PERPLEXITY_MAX_TOKENS_NORMAL', '8000')),
    'search_mode_expert': os.getenv('PERPLEXITY_SEARCH_MODE_EXPERT', 'web'),
    'search_mode_normal': os.getenv('PERPLEXITY_SEARCH_MODE_NORMAL', 'web'),
}

# OpenAI API Configuration (через прокси)
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')  # None если нет ключа
OPENAI_PROXY_URL = os.getenv('OPENAI_PROXY_URL', 'https://turkish.cfu24.ru/get-gpt-answer/')

# Search Domains for Perplexity (extended list)
# Используем основные домены без поддоменов для более широкого охвата
PERPLEXITY_SEARCH_DOMAINS = [
    "garant.ru",        # было ivo.garant.ru
    "consultant.ru",    # остается
    "glavbukh.ru",      # остается
    "kontur.ru",        # остается
    "1jur.ru",          # остается
    "cntd.ru",          # остается
    "1c.ru",            # было its.1c.ru
    "moedelo.org",      # остается
    "gov.ru",           # было pravo.gov.ru
    "minjust.ru"        # было pravo.minjust.ru
]

# Logging

# LOGGING = {
#     'version': 1,
#     'disable_existing_loggers': False,
#     'formatters': {
#         'json': {
#             '()': 'pythonjsonlogger.jsonlogger.JsonFormatter',
#         },
#     },
#     'handlers': {
#         'file': {
#             'level': 'INFO',
#             'class': 'logging.FileHandler',
#             'filename': BASE_DIR / 'logs' / 'legal_ai.log',
#             'formatter': 'json',
#         },
#         'console': {
#             'level': 'DEBUG',
#             'class': 'logging.StreamHandler',
#             'formatter': 'json',
#         },
#     },
#     'loggers': {
#         'django': {
#             'handlers': ['file', 'console'],
#             'level': 'DEBUG',
#             'propagate': True,
#         },
#     },
# }
#
# LOGGER = logging.getLogger('django')

LOGGER = loguru.logger
LOGGER.remove()
LOGGER.add(sink=sys.stdout, level='DEBUG')

# Создаем уникальное имя файла для каждого процесса
process_id = os.getpid()
log_filename = f'{BASE_DIR}/logs/logs_{process_id}.json'

LOGGER.add(
    sink=log_filename,
    format="{time} {level} {message}",
    serialize=True,
    level='DEBUG',
    rotation='5 MB',
    compression="zip",
    enqueue=True,
    backtrace=True,
    diagnose=True,
    catch=True
)

CSRF_TRUSTED_ORIGINS = [
    env('BASE_URL'),
    'https://peaceful-severely-quail.ngrok-free.app'
]

CORS_ALLOWED_ORIGINS = [
    env('BASE_URL'),
    "http://localhost:3000",
    "http://localhost:8000",
    "https://peaceful-severely-quail.ngrok-free.app",
]

CORS_ALLOW_CREDENTIALS = True  # Для cookie
CSRF_COOKIE_SECURE = False  # Если нет HTTPS
CSRF_COOKIE_SAMESITE = 'Lax'  # Или 'None' + SECURE=True для кросс-доменных запросов
CSRF_USE_SESSIONS = False  # По умолчанию False (токен в куках, а не в сессии)


OPENAI_PROXY_URL = 'https://turkish.cfu24.ru/get-gpt-answer/'

YOOKASSA_SHOP_ID = env('YOOKASSA_SHOP_ID')
YOOKASSA_SECRET_KEY = env('YOOKASSA_SECRET_KEY')


EMAIL_BACKEND = env('EMAIL_BACKEND')
EMAIL_HOST = env('EMAIL_HOST')
EMAIL_PORT = env('EMAIL_PORT')
EMAIL_USE_TLS = env('EMAIL_USE_TLS')
EMAIL_HOST_USER = env('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD')
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL')


PERPLEXITY_SEARCH_DOMAINS = [
    "ivo.garant.ru",
    "consultant.ru",
    "glavbukh.ru",
    "kontur.ru",
    "1jur.ru",
    "cntd.ru",
    "its.1c.ru",
    "moedelo.org"
]

REST_FRAMEWORK = {
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_RENDERER_CLASSES': [
        'legal_ai.api.renderers.ApiRenderer',
    ],
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ]
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=3600),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    'AUTH_COOKIE': 'access_token',  # Название cookie
    'AUTH_COOKIE_HTTP_ONLY': True,
    'AUTH_COOKIE_SECURE': not DEBUG,
    'AUTH_COOKIE_SAMESITE': 'Lax',
}


SPECTACULAR_SETTINGS = {
    'TITLE': 'Legal AI API',
    'DESCRIPTION': 'API для системы юридического ассистента',
    'VERSION': '2.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SWAGGER_UI_DIST': 'SIDECAR',
    'SWAGGER_UI_FAVICON_HREF': 'SIDECAR',
    'REDOC_DIST': 'SIDECAR',

    # Для JWT авторизации в Swagger UI
    'SECURITY': [{
        'bearerAuth': {
            'type': 'http',
            'scheme': 'bearer',
            'bearerFormat': 'JWT',
        }
    }],
    'SERVERS': [{'url': 'http://127.0.0.1:8000'}],
}