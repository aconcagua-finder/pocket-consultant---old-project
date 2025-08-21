# Legal AI Assistant

Веб-приложение на Django для взаимодействия с AI-ассистентом по юридическим вопросам.

## Особенности

- Чат с AI-ассистентом на основе Perplexity API
- Система аутентификации пользователей
- История диалогов
- Система обратной связи
- Административная панель для просмотра статистики

## Требования

- Python 3.8+
- Django 5.2
- Perplexity API ключ

## Установка

1. Клонируйте репозиторий:
```bash
git clone <repository-url>
cd legal-ai-assistant
```

2. Создайте виртуальное окружение и активируйте его:
```bash
python -m venv venv
source venv/bin/activate  # для Linux/Mac
# или
venv\Scripts\activate  # для Windows
```

3. Установите зависимости:
```bash
pip install -r requirements.txt
```

4. Создайте файл .env и настройте переменные окружения:
```
DEBUG=True
DJANGO_SECRET_KEY=your-secret-key-here
ALLOWED_HOSTS=localhost,127.0.0.1
PERPLEXITY_API_KEY=your-perplexity-api-key-here
```

5. Примените миграции:
```bash
python manage.py migrate
```

6. Создайте суперпользователя:
```bash
python manage.py createsuperuser
```

## Запуск

### Локальная разработка

1. Запустите сервер разработки:
```bash
python manage.py runserver
```

2. Откройте браузер и перейдите по адресу http://localhost:8000

### Docker

1. Запустите все сервисы через Docker Compose:
```bash
docker-compose up -d
```

2. Приложение будет доступно по адресу http://localhost:8000

## Структура проекта

```
legal_ai/
├── core/           # Основное приложение
├── users/          # Управление пользователями
├── chat/           # Функционал чата
├── feedback/       # Система обратной связи
├── static/         # Статические файлы
├── templates/      # HTML шаблоны
└── manage.py       # Скрипт управления Django
```

## Последние изменения

### 2025-08-21
- Оптимизирована интеграция с Perplexity API для использования расширенного контекста поиска
- Реализована поддержка параметра search_context_size через web_search_options 
- Увеличены лимиты токенов: 8000 для обычного режима, 16000 для экспертного
- Добавлена конфигурация параметров Perplexity через переменные окружения
- Улучшено качество ответов за счет использования режима high для глубокого поиска
- Добавлена фильтрация доменов для экспертного режима (официальные источники)
- Улучшена система автоматического скролла в чате
- Оптимизирован MutationObserver для определения типа сообщений

## Лицензия

MIT 