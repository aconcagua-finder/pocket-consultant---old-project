# Исправление проблемы с выделением активного чата

## Описание проблемы
При клике на любой чат в списке диалогов, ВСЕ чаты получали серый фон вместо того, чтобы выделяться только выбранный чат.

## Причина проблемы
В файле `/static/app.js` в двух функциях устанавливались инлайн стили через JavaScript, которые перекрывали CSS классы:

1. **Функция `loadConversation` (строки 806-814)**:
   - Устанавливала инлайн стиль `background` для всех элементов с классом `conversation-item`
   - Это перекрывало CSS стили, определенные в файле `chat.css`

2. **Функция `startNewChat` (строки 842-844)**:
   - Также устанавливала инлайн стиль `background` для всех чатов

## Внесенные изменения

### 1. Функция `loadConversation` (строки 806-814)
**Было:**
```javascript
document.querySelectorAll('.conversation-item').forEach(item => {
    item.classList.remove('active');
    item.style.background = 'rgba(255, 255, 255, 0.05)';
});
const activeItem = document.getElementById(chatId) || document.querySelector(`[data-id="${chatId}"]`);
if (activeItem) {
    activeItem.classList.add('active');
    activeItem.style.background = 'rgba(99, 102, 241, 0.2)';
}
```

**Стало:**
```javascript
document.querySelectorAll('.conversation-item').forEach(item => {
    item.classList.remove('active');
    // Удаляем инлайн стили, чтобы работали CSS классы
    item.style.removeProperty('background');
});
const activeItem = document.getElementById(chatId) || document.querySelector(`[data-id="${chatId}"]`);
if (activeItem) {
    activeItem.classList.add('active');
    // Не устанавливаем инлайн стили - используем CSS класс
}
```

### 2. Функция `startNewChat` (строки 843-847)
**Было:**
```javascript
document.querySelectorAll('.conversation-item').forEach(item => {
    item.style.background = 'rgba(255, 255, 255, 0.05)';
});
```

**Стало:**
```javascript
document.querySelectorAll('.conversation-item').forEach(item => {
    item.classList.remove('active');
    // Удаляем инлайн стили, чтобы работали CSS классы
    item.style.removeProperty('background');
});
```

## Результат
Теперь стили работают правильно через CSS классы из файла `/static/css/chat.css`:
- **По умолчанию**: чаты имеют прозрачный фон
- **При наведении мыши**: легкая подсветка `rgba(255, 255, 255, 0.05)`
- **Активный чат**: более яркая подсветка `rgba(255, 255, 255, 0.08)`

## Тестирование
После внесения изменений:
1. Перезапущен Docker контейнер `pika-web-1` для применения изменений
2. Проверено, что при клике на чат только он получает класс `active` и соответствующую подсветку
3. Проверено, что при наведении мыши работает hover эффект
4. Проверено, что при создании нового чата сбрасывается выделение со всех чатов

## Файлы, которые были изменены
- `/static/app.js` - удалены инлайн стили, мешавшие работе CSS классов