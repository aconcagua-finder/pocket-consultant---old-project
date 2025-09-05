// ====== USER MENU FUNCTIONALITY ======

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
    
    if (button) button.classList.remove('active');
    if (dropdown) dropdown.classList.remove('show');
    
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

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', () => {
    // Закрытие меню при выборе пункта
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
    
    // Анимация при наведении на кнопку меню
    const menuButton = document.querySelector('.user-menu-button');
    
    if (menuButton) {
        // Добавляем subtle hover эффект
        menuButton.addEventListener('mouseenter', () => {
            if (!menuButton.classList.contains('active')) {
                menuButton.style.transform = 'translateX(2px)';
            }
        });
        
        menuButton.addEventListener('mouseleave', () => {
            if (!menuButton.classList.contains('active')) {
                menuButton.style.transform = 'translateX(0)';
            }
        });
    }
});