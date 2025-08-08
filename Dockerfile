# Используем официальный образ Python
FROM python:3.10-slim


# Устанавливаем зависимости для PostgreSQL и других необходимых пакетов
RUN apt-get update && apt-get install -y \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    libpq-dev \
    python3-dev \ 
    build-essential \
    shared-mime-info \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Устанавливаем рабочую директорию
WORKDIR /app

# Копируем файл зависимостей в контейнер
COPY requirements.txt /app/

# Устанавливаем зависимости Python
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# Копируем проект в контейнер
COPY . /app/

# Ожидание команды запуска Celery или сервера Django
#CMD ["gunicorn", "--bind", "0.0.0.0:8000", "legal_ai.wsgi:application"]
