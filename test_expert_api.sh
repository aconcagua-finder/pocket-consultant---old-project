#!/bin/bash

echo "=== Тест экспертного режима через API ==="

# Настройки
BASE_URL="http://localhost"
EMAIL="lasqa@test.ru"
PASSWORD="lasqa2024"

# 1. Логинимся и получаем сессию
echo "1. Логинимся..."
CSRF=$(curl -s -c cookies.txt "$BASE_URL/users/login/" | grep -oP 'name="csrfmiddlewaretoken" value="\K[^"]+' | head -1)
echo "CSRF token: $CSRF"

LOGIN_RESPONSE=$(curl -s -b cookies.txt -c cookies.txt \
  -X POST "$BASE_URL/users/login/" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -H "Referer: $BASE_URL/users/login/" \
  -d "csrfmiddlewaretoken=$CSRF&email=$EMAIL&password=$PASSWORD")

echo "Logged in successfully"

# 2. Получаем новый CSRF токен для API запросов
CSRF=$(curl -s -b cookies.txt "$BASE_URL/chat/" | grep -oP 'csrfToken["\s]*:["\s]*["\047]\K[^"\047]+' | head -1)
if [ -z "$CSRF" ]; then
    CSRF=$(curl -s -b cookies.txt "$BASE_URL/chat/" | grep -oP 'name="csrfmiddlewaretoken" value="\K[^"]+' | head -1)
fi
echo "New CSRF: $CSRF"

# 3. Создаем экспертный диалог
echo -e "\n2. Создаем экспертный диалог..."
CHAT_RESPONSE=$(curl -s -b cookies.txt \
  -X POST "$BASE_URL/chat/create_conversation/" \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: $CSRF" \
  -H "Referer: $BASE_URL/chat/" \
  -d '{"is_expert": true}')

echo "Response: $CHAT_RESPONSE"
CHAT_ID=$(echo $CHAT_RESPONSE | grep -oP '"chat_id":\s*\K\d+')
echo "Created chat ID: $CHAT_ID"

# 4. Отправляем первое сообщение
echo -e "\n3. Отправляем первое сообщение (ожидаем уточняющие вопросы)..."
FIRST_MESSAGE=$(curl -s -b cookies.txt \
  -X POST "$BASE_URL/chat/send_message/" \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: $CSRF" \
  -H "Referer: $BASE_URL/chat/" \
  -d '{
    "messages": [{"role": "user", "content": "Хочу открыть ИП для разработки программного обеспечения"}],
    "is_expert": true,
    "conversation_id": '"$CHAT_ID"',
    "settings": {"max_tokens": 4096, "temperature": 0.7}
  }')

echo "First response (truncated):"
echo "$FIRST_MESSAGE" | jq -r '.assistant_message' 2>/dev/null | head -20

# Ждем немного
sleep 3

# 5. Отправляем второе сообщение с уточнениями
echo -e "\n4. Отправляем второе сообщение с уточнениями..."
SECOND_MESSAGE=$(curl -s -b cookies.txt \
  -X POST "$BASE_URL/chat/send_message/" \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: $CSRF" \
  -H "Referer: $BASE_URL/chat/" \
  -d '{
    "messages": [
      {"role": "user", "content": "Я в Москве, буду делать мобильные приложения, клиенты - российские компании, опыта ИП не было"}
    ],
    "is_expert": true,
    "conversation_id": '"$CHAT_ID"',
    "settings": {"max_tokens": 4096, "temperature": 0.7}
  }')

echo "Second response (truncated):"
echo "$SECOND_MESSAGE" | jq -r '.assistant_message' 2>/dev/null | head -20

echo -e "\n=== Тест завершен ==="
echo "Проверьте Docker логи: docker logs ai-3-web-1 --tail 50"
echo "Ищите строки с 'ЭКСПЕРТНЫЙ режим' и 'Режим обработки'"

# Очистка
rm -f cookies.txt