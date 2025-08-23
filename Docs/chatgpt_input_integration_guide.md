# Руководство по интеграции ChatGPT-style формы ввода

## Обзор дизайна

Современная форма ввода в стиле ChatGPT для темной темы с следующими ключевыми особенностями:

### Визуальные характеристики
- **Парящий эффект**: Форма "плавает" над контентом с глубокими тенями
- **Округлые края**: border-radius 12px для основной формы
- **Градиентный фон**: Плавный переход от фона к прозрачности
- **Встроенная кнопка**: Кнопка отправки внутри поля ввода справа
- **Минималистичный дизайн**: Без лишних элементов и декораций

### Функциональные особенности
- **Автоматическая высота**: Textarea растет при вводе текста (max-height: 200px)
- **Плавные анимации**: Cubic-bezier переходы для всех интерактивных элементов
- **Визуальная обратная связь**: Подсветка при фокусе, анимации при отправке
- **Счетчик символов**: Появляется при фокусе на поле
- **Индикатор набора**: Анимированные точки при обработке

## HTML структура

### Минимальная структура
```html
<div class="chatgpt-input-container">
    <div class="chatgpt-input-wrapper">
        <form class="chatgpt-input-form" onsubmit="return false;">
            <textarea 
                class="chatgpt-textarea" 
                id="messageInput"
                placeholder="Отправьте сообщение..."
                rows="1"
                maxlength="4000"
            ></textarea>
            
            <button type="submit" class="chatgpt-send-button" id="sendButton">
                <svg fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" 
                          d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"></path>
                </svg>
            </button>
        </form>
    </div>
</div>
```

### Полная структура с дополнительными элементами
```html
<div class="chatgpt-input-container">
    <div class="chatgpt-input-wrapper">
        <!-- Индикатор набора -->
        <div class="chatgpt-typing-indicator" id="typingIndicator">
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
        </div>

        <!-- Подсказки (опционально) -->
        <div class="chatgpt-suggestions">
            <button class="chatgpt-suggestion">Расскажи подробнее</button>
            <button class="chatgpt-suggestion">Приведи пример</button>
            <button class="chatgpt-suggestion">Объясни проще</button>
        </div>

        <form class="chatgpt-input-form" onsubmit="return false;">
            <!-- Дополнительные действия -->
            <div class="chatgpt-input-actions">
                <button type="button" class="chatgpt-action-button" title="Прикрепить файл">
                    <!-- SVG иконка -->
                </button>
            </div>

            <!-- Текстовое поле -->
            <textarea 
                class="chatgpt-textarea" 
                id="messageInput"
                placeholder="Отправьте сообщение..."
                rows="1"
                maxlength="4000"
            ></textarea>

            <!-- Кнопка отправки -->
            <button type="submit" class="chatgpt-send-button" id="sendButton">
                <!-- SVG иконка -->
            </button>

            <!-- Счетчик символов -->
            <div class="chatgpt-char-counter" id="charCounter">0 / 4000</div>
        </form>
    </div>
</div>
```

## CSS стили

### Основные переменные
```css
:root {
    --primary: #6366F1;
    --primary-dark: #4F46E5;
    --background: #1A1B26;
    --background-light: #1E1F2E;
    --text: #E2E8F0;
    --text-dim: #94A3B8;
    --input-bg: #2D2E3F;
    --input-border: #3F4051;
    --input-shadow: 0 10px 40px rgba(0, 0, 0, 0.4);
}
```

### Ключевые стили
```css
/* Контейнер формы */
.chatgpt-input-container {
    position: fixed;
    bottom: 0;
    left: 320px; /* Или 0 для полной ширины */
    right: 0;
    background: linear-gradient(to top, var(--background) 70%, transparent);
    padding: 20px;
    z-index: 100;
}

/* Форма ввода */
.chatgpt-input-form {
    background: var(--input-bg);
    border: 1px solid var(--input-border);
    border-radius: 12px;
    padding: 12px 16px;
    display: flex;
    align-items: flex-end;
    gap: 12px;
    box-shadow: var(--input-shadow);
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

/* Эффект фокуса */
.chatgpt-input-form:focus-within {
    border-color: var(--primary);
    box-shadow: 
        var(--input-shadow),
        0 0 0 1px var(--primary),
        0 0 20px rgba(99, 102, 241, 0.15);
    transform: translateY(-2px);
}
```

## JavaScript функциональность

### Автоматическая подстройка высоты
```javascript
function adjustTextareaHeight(textarea) {
    textarea.style.height = 'auto';
    const newHeight = Math.min(textarea.scrollHeight, 200);
    textarea.style.height = newHeight + 'px';
}

textarea.addEventListener('input', () => {
    adjustTextareaHeight(textarea);
});
```

### Отправка по Enter
```javascript
textarea.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        if (textarea.value.trim()) {
            handleSend();
        }
    }
});
```

### Счетчик символов
```javascript
function updateCharCounter(textarea, counter) {
    const length = textarea.value.length;
    const max = textarea.maxLength;
    counter.textContent = `${length} / ${max}`;
    
    counter.classList.remove('warning', 'error');
    if (length > max * 0.9) {
        counter.classList.add('error');
    } else if (length > max * 0.7) {
        counter.classList.add('warning');
    }
}
```

## Интеграция в существующий проект

### Вариант 1: Замена существующей формы

1. Замените текущий `.input-container` на новую структуру
2. Добавьте CSS стили из `chatgpt_input_styles.css`
3. Обновите JavaScript для работы с новыми элементами

### Вариант 2: Постепенная миграция

1. Добавьте класс `chatgpt-style` к существующему контейнеру:
```html
<div class="input-container chatgpt-style">
```

2. Используйте переопределяющие стили:
```css
.input-container.chatgpt-style {
    /* Новые стили */
}
```

3. Постепенно мигрируйте функциональность

### Вариант 3: Параллельная реализация

1. Создайте новую форму рядом со старой
2. Переключайтесь между ними через feature flag
3. После тестирования удалите старую версию

## Адаптация под проект

### Изменение цветов
```css
/* Переопределите переменные в вашем основном CSS */
:root {
    --input-bg: #2D2E3F; /* Ваш цвет фона */
    --input-border: #3F4051; /* Ваш цвет границы */
    --primary: #6366F1; /* Ваш основной цвет */
}
```

### Изменение размеров
```css
/* Компактная версия */
.chatgpt-input-form.compact {
    padding: 8px 12px;
    border-radius: 8px;
}

/* Большая версия */
.chatgpt-input-form.large {
    padding: 16px 20px;
    border-radius: 16px;
}
```

### Позиционирование
```css
/* Для проекта с боковой панелью */
.chatgpt-input-container {
    left: 320px; /* Ширина боковой панели */
}

/* Для полноэкранного чата */
.chatgpt-input-container {
    left: 0;
}

/* Для центрированного чата */
.chatgpt-input-wrapper {
    max-width: 768px;
    margin: 0 auto;
}
```

## Мобильная адаптация

### Ключевые моменты
1. **Размер шрифта 16px** для предотвращения зума на iOS
2. **Safe area insets** для iPhone X+
3. **Уменьшенные отступы** для экономии места
4. **Упрощенная функциональность** (скрыть дополнительные кнопки)

```css
@media (max-width: 768px) {
    .chatgpt-input-container {
        left: 0;
        padding: 12px;
        padding-bottom: env(safe-area-inset-bottom, 16px);
    }
    
    .chatgpt-textarea {
        font-size: 16px; /* Важно для iOS */
    }
    
    .chatgpt-input-actions {
        display: none; /* Скрываем на мобильных */
    }
}
```

## Производительность

### Оптимизации
1. **Debounce для автоподстройки высоты**
2. **Will-change для анимаций**
3. **Transform вместо position для анимаций**
4. **RequestAnimationFrame для плавных переходов**

```javascript
// Debounce для оптимизации
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

const debouncedAdjust = debounce(adjustTextareaHeight, 100);
```

## Доступность (Accessibility)

### ARIA атрибуты
```html
<textarea 
    aria-label="Сообщение"
    aria-describedby="charCounter"
    aria-required="true"
></textarea>

<button 
    aria-label="Отправить сообщение"
    aria-disabled="true"
></button>
```

### Клавиатурная навигация
- **Tab**: Переход между элементами
- **Enter**: Отправка сообщения
- **Shift+Enter**: Новая строка
- **Escape**: Очистка поля (опционально)

## Тестирование

### Чек-лист
- [ ] Автоподстройка высоты работает корректно
- [ ] Отправка по Enter функционирует
- [ ] Shift+Enter создает новую строку
- [ ] Счетчик символов обновляется
- [ ] Кнопка отправки активна/неактивна правильно
- [ ] Анимации плавные
- [ ] Форма адаптивна на мобильных
- [ ] Нет конфликтов со существующими стилями
- [ ] Работает во всех целевых браузерах

## Примеры использования

### Базовая инициализация
```javascript
document.addEventListener('DOMContentLoaded', () => {
    const form = new ChatGPTInputForm({
        container: '.chatgpt-input-container',
        onSend: (message) => {
            console.log('Отправка:', message);
            // Ваша логика отправки
        },
        maxLength: 4000,
        placeholder: 'Отправьте сообщение...'
    });
});
```

### Интеграция с существующим чатом
```javascript
// Замена существующей формы
const oldForm = document.querySelector('.input-container');
const newForm = createChatGPTForm();
oldForm.replaceWith(newForm);

// Перенос обработчиков
newForm.addEventListener('submit', existingSendHandler);
```

## Заключение

Данный дизайн формы ввода обеспечивает:
- Современный внешний вид в стиле ChatGPT
- Отличную UX с автоподстройкой и анимациями
- Полную адаптивность для всех устройств
- Легкую интеграцию в существующий проект
- Высокую производительность и доступность

Файлы для интеграции:
- `chatgpt_input_form_design.html` - Демо страница
- `chatgpt_input_styles.css` - Готовые стили
- `chatgpt_input_integration_guide.md` - Это руководство