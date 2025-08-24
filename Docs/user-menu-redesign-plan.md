# План редизайна нижнего меню в стиле ChatGPT/Claude

## Текущее состояние
- 3 отдельные кнопки внизу сайдбара: "Оставить отзыв", "Личный кабинет", "Перейти на платный тариф"
- Кнопки расположены горизонтально в блоке `.control-buttons`
- Используются иконки с тултипами

## Целевой дизайн
- Компактная кнопка с email пользователя и тарифом
- При клике открывается dropdown меню со всеми опциями
- Минималистичный стиль как в ChatGPT и Claude

## План реализации

### 1. HTML структура

Заменить блок `.control-buttons` в файле `templates/chat/chat_2.html` (строки 91-120):

```html
<!-- Новое меню пользователя в стиле ChatGPT/Claude -->
<div class="user-menu-container">
    <button class="user-menu-button" onclick="toggleUserMenu(event)">
        <div class="user-menu-info">
            <div class="user-email">{{ user_email }}</div>
            <div class="user-plan">
                {% if tariff_name == 'Premium' %}
                    <span class="plan-badge premium">Premium</span>
                {% elif tariff_name == 'Freemium' %}
                    <span class="plan-badge free">Бесплатный</span>
                {% else %}
                    <span class="plan-badge">{{ tariff_name }}</span>
                {% endif %}
            </div>
        </div>
        <svg class="menu-chevron" width="16" height="16" viewBox="0 0 16 16" fill="none">
            <path d="M4 6L8 10L12 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
    </button>
    
    <div class="user-dropdown-menu" id="userDropdownMenu">
        <div class="dropdown-section">
            <div class="dropdown-item" onclick="showProfile()">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                <span>Личный кабинет</span>
            </div>
            
            {% if tariff_name != 'Premium' %}
            <div class="dropdown-item" onclick="upgradeToPro()">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
                    <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                <span>Улучшить до Premium</span>
                <span class="upgrade-badge">PRO</span>
            </div>
            {% endif %}
            
            <div class="dropdown-item" onclick="showFeedbackModal()">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
                    <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                <span>Оставить отзыв</span>
            </div>
        </div>
        
        <div class="dropdown-divider"></div>
        
        <div class="dropdown-section">
            <div class="dropdown-item" onclick="logout()">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
                    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                <span>Выйти</span>
            </div>
        </div>
    </div>
</div>
```

### 2. CSS стили

Добавить в файл `static/css/chat.css`:

```css
/* ====== USER MENU (ChatGPT/Claude Style) ====== */

.user-menu-container {
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    padding: 12px;
    border-top: 1px solid rgba(255, 255, 255, 0.1);
}

/* Главная кнопка меню */
.user-menu-button {
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 12px;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    cursor: pointer;
    transition: all 0.2s ease;
    color: var(--text);
    font-family: inherit;
    text-align: left;
}

.user-menu-button:hover {
    background: rgba(255, 255, 255, 0.05);
    border-color: rgba(255, 255, 255, 0.1);
}

.user-menu-button.active {
    background: rgba(255, 255, 255, 0.08);
    border-color: rgba(255, 255, 255, 0.15);
}

/* Информация пользователя */
.user-menu-info {
    display: flex;
    flex-direction: column;
    gap: 4px;
    flex: 1;
    min-width: 0; /* Для text-overflow */
}

.user-email {
    font-size: 14px;
    font-weight: 500;
    color: var(--text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.user-plan {
    font-size: 12px;
    color: var(--text-dim);
}

/* Бейджи тарифов */
.plan-badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 4px;
    font-weight: 500;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

.plan-badge.premium {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
}

.plan-badge.free {
    background: rgba(148, 163, 184, 0.2);
    color: var(--text-dim);
}

/* Иконка chevron */
.menu-chevron {
    color: var(--text-dim);
    transition: transform 0.2s ease;
    flex-shrink: 0;
}

.user-menu-button.active .menu-chevron {
    transform: rotate(180deg);
}

/* Dropdown меню */
.user-dropdown-menu {
    position: absolute;
    bottom: calc(100% + 8px);
    left: 12px;
    right: 12px;
    background: var(--secondary-dark);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 12px;
    padding: 8px;
    box-shadow: 0 10px 40px rgba(0, 0, 0, 0.5),
                0 2px 10px rgba(0, 0, 0, 0.3);
    opacity: 0;
    visibility: hidden;
    transform: translateY(10px);
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
    z-index: 1000;
    max-height: calc(100vh - 200px);
    overflow-y: auto;
}

.user-dropdown-menu.show {
    opacity: 1;
    visibility: visible;
    transform: translateY(0);
}

/* Секции в dropdown */
.dropdown-section {
    padding: 4px 0;
}

/* Пункты меню */
.dropdown-item {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 12px;
    border-radius: 8px;
    cursor: pointer;
    transition: all 0.15s ease;
    color: var(--text);
    font-size: 14px;
    position: relative;
}

.dropdown-item:hover {
    background: rgba(255, 255, 255, 0.08);
}

.dropdown-item:active {
    background: rgba(255, 255, 255, 0.05);
    transform: scale(0.98);
}

.dropdown-item svg {
    width: 18px;
    height: 18px;
    color: var(--text-dim);
    flex-shrink: 0;
}

.dropdown-item:hover svg {
    color: var(--text);
}

.dropdown-item span {
    flex: 1;
}

/* Бейдж для апгрейда */
.upgrade-badge {
    background: var(--primary);
    color: white;
    padding: 2px 6px;
    border-radius: 4px;
    font-size: 10px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-left: auto;
}

/* Разделитель */
.dropdown-divider {
    height: 1px;
    background: rgba(255, 255, 255, 0.1);
    margin: 8px 0;
}

/* Анимация при открытии */
@keyframes dropdownFadeIn {
    from {
        opacity: 0;
        transform: translateY(10px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

/* Скроллбар для dropdown */
.user-dropdown-menu::-webkit-scrollbar {
    width: 6px;
}

.user-dropdown-menu::-webkit-scrollbar-track {
    background: transparent;
}

.user-dropdown-menu::-webkit-scrollbar-thumb {
    background: rgba(255, 255, 255, 0.2);
    border-radius: 3px;
}

.user-dropdown-menu::-webkit-scrollbar-thumb:hover {
    background: rgba(255, 255, 255, 0.3);
}

/* Адаптив для мобильных */
@media (max-width: 768px) {
    .user-menu-container {
        display: none; /* Скрываем в мобильной версии, там своё меню */
    }
}

/* Затемнение фона при открытом меню */
.user-menu-backdrop {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 999;
    display: none;
}

.user-menu-backdrop.show {
    display: block;
}
```

### 3. JavaScript функционал

Добавить в файл `static/app.js` или создать отдельный файл:

```javascript
// Функция для toggle dropdown меню
function toggleUserMenu(event) {
    event.stopPropagation();
    
    const button = event.currentTarget;
    const dropdown = document.getElementById('userDropdownMenu');
    const isOpen = dropdown.classList.contains('show');
    
    if (isOpen) {
        closeUserMenu();
    } else {
        openUserMenu();
    }
}

// Открытие меню
function openUserMenu() {
    const button = document.querySelector('.user-menu-button');
    const dropdown = document.getElementById('userDropdownMenu');
    
    button.classList.add('active');
    dropdown.classList.add('show');
    
    // Добавляем обработчик для закрытия при клике вне меню
    setTimeout(() => {
        document.addEventListener('click', handleOutsideClick);
    }, 0);
}

// Закрытие меню
function closeUserMenu() {
    const button = document.querySelector('.user-menu-button');
    const dropdown = document.getElementById('userDropdownMenu');
    
    button.classList.remove('active');
    dropdown.classList.remove('show');
    
    // Убираем обработчик
    document.removeEventListener('click', handleOutsideClick);
}

// Обработчик клика вне меню
function handleOutsideClick(event) {
    const dropdown = document.getElementById('userDropdownMenu');
    const button = document.querySelector('.user-menu-button');
    
    if (!dropdown.contains(event.target) && !button.contains(event.target)) {
        closeUserMenu();
    }
}

// Закрытие меню при выборе пункта
document.addEventListener('DOMContentLoaded', () => {
    const dropdownItems = document.querySelectorAll('.dropdown-item');
    dropdownItems.forEach(item => {
        item.addEventListener('click', () => {
            closeUserMenu();
        });
    });
    
    // Закрытие по Escape
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            closeUserMenu();
        }
    });
});

// Анимация при наведении
document.addEventListener('DOMContentLoaded', () => {
    const menuButton = document.querySelector('.user-menu-button');
    
    if (menuButton) {
        // Добавляем subtle hover эффект
        menuButton.addEventListener('mouseenter', () => {
            menuButton.style.transform = 'translateX(2px)';
        });
        
        menuButton.addEventListener('mouseleave', () => {
            menuButton.style.transform = 'translateX(0)';
        });
    }
});
```

### 4. Дополнительные улучшения

#### 4.1 Индикатор активного тарифа
```css
/* Анимированная точка для Premium */
.plan-badge.premium::before {
    content: '';
    position: absolute;
    top: 4px;
    right: 4px;
    width: 6px;
    height: 6px;
    background: #10B981;
    border-radius: 50%;
    animation: pulse 2s infinite;
}

@keyframes pulse {
    0%, 100% {
        opacity: 1;
        transform: scale(1);
    }
    50% {
        opacity: 0.5;
        transform: scale(1.2);
    }
}
```

#### 4.2 Skeleton loading при загрузке данных
```css
.user-menu-skeleton {
    animation: skeleton-loading 1.5s infinite;
}

@keyframes skeleton-loading {
    0%, 100% {
        opacity: 0.5;
    }
    50% {
        opacity: 1;
    }
}
```

#### 4.3 Темы и кастомизация
```css
/* Поддержка светлой темы */
[data-theme="light"] .user-menu-button {
    background: white;
    color: #1a1a1a;
    border-color: #e5e5e5;
}

[data-theme="light"] .user-dropdown-menu {
    background: white;
    border-color: #e5e5e5;
    box-shadow: 0 10px 40px rgba(0, 0, 0, 0.1);
}
```

### 5. Интеграция с существующим кодом

1. **Удалить старый блок** `.control-buttons` из HTML (строки 91-120)
2. **Удалить старые стили** для `.control-buttons`, `.action-buttons`, `.action-button` из CSS
3. **Обновить мобильную версию** - добавить аналогичное меню в мобильный вид
4. **Проверить функции** `showProfile()`, `upgradeToPro()`, `showFeedbackModal()`, `logout()` - они должны остаться без изменений

### 6. Тестирование

- [ ] Проверить отображение email и тарифа
- [ ] Проверить открытие/закрытие dropdown
- [ ] Проверить работу всех пунктов меню
- [ ] Проверить закрытие при клике вне меню
- [ ] Проверить закрытие по Escape
- [ ] Проверить адаптивность
- [ ] Проверить анимации
- [ ] Проверить совместимость с темной темой

### 7. Оптимизация производительности

- Использовать `will-change: transform` для анимаций
- Добавить `contain: layout style` для dropdown меню
- Использовать `passive: true` для event listeners где возможно
- Минифицировать CSS и JS для production