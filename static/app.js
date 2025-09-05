// Определяем базовый URL из текущего пути
const basePath = window.location.pathname.split('/').filter(Boolean);
const baseUrl = window.location.origin;

// Состояние боковой панели
let sidebarCollapsed = localStorage.getItem('sidebarCollapsed') === 'true';

let currentMessages = [];
let currentConversationId = null;
let is_expert = false;
let isInitialLoad = true; // Track if this is the first load of messages
let messagesLoaded = 0; // Count loaded messages
let conversationCache = new Map(); // Cache for preloaded conversations
let preloadTimeout = null; // Timeout for preloading
let isLoadingConversation = false; // Флаг загрузки диалога
let currentlyLoadingChatId = null; // ID загружаемого чата для предотвращения дублей

// ScrollManager для централизованного управления прокруткой
const scrollManager = {
    isScrolling: false,
    scrollQueue: [],
    pendingScroll: null,
    
    scheduleScroll(scrollFunction, priority = 0) {
        // Отменяем предыдущий запланированный скролл
        if (this.pendingScroll) {
            cancelAnimationFrame(this.pendingScroll);
        }
        
        // Планируем новый скролл на следующий кадр
        this.pendingScroll = requestAnimationFrame(() => {
            this.pendingScroll = null;
            
            // Выполняем скролл только если не идёт другой скролл
            if (!this.isScrolling) {
                this.isScrolling = true;
                scrollFunction();
                
                // Сбрасываем флаг после завершения анимации
                setTimeout(() => {
                    this.isScrolling = false;
                }, 350); // Время анимации smooth scroll
            }
        });
    }
};

// HTML escaping function for XSS protection
function escapeHtml(unsafe) {
    return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// Fetch with timeout wrapper
async function fetchWithTimeout(url, options = {}, timeout = 120000) { // Увеличен таймаут до 120 секунд для AI запросов
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeout);
    
    try {
        const response = await fetch(url, {
            ...options,
            signal: controller.signal
        });
        clearTimeout(timeoutId);
        return response;
    } catch (error) {
        clearTimeout(timeoutId);
        if (error.name === 'AbortError') {
            console.error(`Request timeout after ${timeout/1000} seconds`);
            throw new Error(`Request timeout after ${timeout/1000} seconds`);
        }
        throw error;
    }
}

// Display citations with collapsible list
function displayCitations(citations, messageId) {
    if (!citations || !Array.isArray(citations) || citations.length === 0) return '';

    // Sources container hidden by default
    let html = `
        <div class="custom-sources-container" id="sources-${messageId}" style="display: none;">
            <div class="custom-sources-title">Источники информации:</div>
            <div class="custom-sources-list">
    `;

    // Show all citations without hiding any
    citations.forEach((citation, index) => {
        const escapedCitation = escapeHtml(citation);
        html += `
            <div class="custom-source-item" id="custom-source-${index + 1}">
                <span class="custom-source-number">${index + 1}.</span>
                <a href="${escapedCitation}" target="_blank" class="custom-source-link">${escapedCitation}</a>
            </div>
        `;
    });

    html += `</div>`;

    // Add hide button that will toggle visibility
    html += `
        <div class="custom-show-more">
            <button class="custom-show-more-btn" onclick="toggleSourcesDisplay('${messageId}')">
                Скрыть источники
            </button>
        </div>
    `;

    html += `</div>`;
    return html;
}

// Toggle visibility of sources container
function toggleSourcesDisplay(messageId) {
    const sourcesContainer = document.getElementById(`sources-${messageId}`);
    if (sourcesContainer) {
        if (sourcesContainer.style.display === 'none') {
            sourcesContainer.style.display = 'block';
            // Update button text when showing
            const button = sourcesContainer.querySelector('.custom-show-more-btn');
            if (button) {
                button.textContent = 'Скрыть источники';
            }
        } else {
            sourcesContainer.style.display = 'none';
            // Don't update button text when hiding as it's inside the hidden container
        }
    }
}

// Эту функцию можно удалить, так как теперь используется toggleSourcesDisplay для всех операций
// Оставляем пустую функцию на случай если где-то еще есть вызовы
function toggleCustomSources(button, totalCount) {
    // Deprecated - теперь используется toggleSourcesDisplay
    const container = button.closest('.custom-sources-container');
    if (container) {
        const messageId = container.id.replace('sources-', '');
        toggleSourcesDisplay(messageId);
    }
}

// Function to scroll to citation source - make it globally accessible
window.scrollToCustomSource = function(num) {
    if (event) event.preventDefault();
    
    const sourceElement = document.getElementById(`custom-source-${num}`);
    if (!sourceElement) {
        console.warn(`Source #custom-source-${num} not found`);
        return false;
    }
    
    // Show sources container if it's hidden
    const container = sourceElement.closest('.custom-sources-container');
    if (container && container.style.display === 'none') {
        container.style.display = 'block';
        // Update button text when showing
        const button = container.querySelector('.custom-show-more-btn');
        if (button) {
            button.textContent = 'Скрыть источники';
        }
    }
    
    // Smooth scroll to element
    sourceElement.scrollIntoView({ behavior: 'smooth', block: 'center' });
    
    // Highlight animation
    sourceElement.style.animation = 'highlightPulse 2s ease';
    setTimeout(() => {
        sourceElement.style.animation = '';
    }, 2000);
    
    return false;
}

// Функция повтора последнего сообщения
window.retryLastMessage = function() {
    console.log('Retry called. Current messages:', currentMessages);
    
    // Удаляем сообщение об ошибке
    const errorMessage = document.querySelector('.error-message');
    if (errorMessage) {
        errorMessage.remove();
    }
    
    // Проверяем что у нас есть последнее сообщение пользователя
    if (currentMessages.length > 0 && currentMessages[currentMessages.length - 1].role === 'user') {
        // Берём последнее пользовательское сообщение
        const lastUserMessage = currentMessages[currentMessages.length - 1].content;
        console.log('Retrying with message:', lastUserMessage);
        
        // Удаляем последнее сообщение пользователя из DOM, чтобы не было дубликата
        const chatMessages = document.querySelectorAll('#chat .message.human');
        if (chatMessages.length > 0) {
            chatMessages[chatMessages.length - 1].remove();
        }
        
        // Уменьшаем массив сообщений на 1, чтобы убрать последнее сообщение пользователя
        currentMessages.pop();
        
        // Отправляем заново с сохранением conversation_id
        document.getElementById('message').value = lastUserMessage;
        sendMessage(new Event('submit'));
    } else {
        console.warn('No user message to retry. Messages:', currentMessages);
    }
}

function showTypingIndicator() {
    const chat = document.getElementById('chat');
    if (!chat) {
        console.error('Chat element not found in showTypingIndicator');
        return null;
    }
    
    let seconds = 0;
    const startTime = Date.now();
    
    const typingDiv = document.createElement('div');
    typingDiv.className = 'message assistant';
    typingDiv.id = 'typing';
    typingDiv.innerHTML = `
        <div class="label">Карманный консультант</div>
        <div class="message-bubble" style="padding: 20px;">
            <div style="display: flex; align-items: center; gap: 12px;">
                <span class="loading-spinner" style="
                    border: 2px solid rgba(64, 224, 208, 0.2);
                    border-radius: 50%;
                    border-top: 2px solid #40E0D0;
                    width: 16px;
                    height: 16px;
                    animation: spin 1s linear infinite;
                    display: inline-block;
                    flex-shrink: 0;
                "></span>
                <span class="loading-text" style="color: #E2E8F0; font-size: 15px; line-height: 1.4; transition: opacity 1s ease;">
                    Ищу информацию <span class="timer" style="color: #9CA3AF; font-size: 14px; margin-left: 8px;">0 сек</span>
                </span>
            </div>
            <div style="color: #9CA3AF; font-size: 13px; margin-top: 12px;">
                Поиск и анализ информации в правовых базах может занять до 30 секунд
            </div>
        </div>
    `;
    chat.appendChild(typingDiv);
    
    // Добавляем стили для анимации если их еще нет
    if (!document.querySelector('#typing-spinner-keyframes')) {
        const style = document.createElement('style');
        style.id = 'typing-spinner-keyframes';
        style.innerHTML = `
            @keyframes spin {
                0% { transform: rotate(0deg); }
                100% { transform: rotate(360deg); }
            }
        `;
        document.head.appendChild(style);
    }
    
    // Вызываем скролл сразу после добавления элемента
    scrollToBottom();

    // Обновляем таймер каждую секунду
    const timerInterval = setInterval(() => {
        seconds = Math.floor((Date.now() - startTime) / 1000);
        const timerElement = typingDiv.querySelector('.timer');
        if (timerElement) {
            timerElement.textContent = `${seconds} сек`;
            
            // Меняем сообщение в зависимости от времени
            const loadingText = typingDiv.querySelector('.loading-text');
            if (loadingText) {
                let newText = '';
                let newTimerColor = '#9CA3AF';
                
                if (seconds < 10) {
                    newText = `Ищу информацию`;
                } else if (seconds < 20) {
                    newText = `Анализирую данные`;
                } else if (seconds < 30) {
                    newText = `Подготавливаю ответ`;
                } else if (seconds < 40) {
                    newText = `Почти готово`;
                    newTimerColor = '#FCD34D';
                } else {
                    newText = `Обработка сложного запроса`;
                    newTimerColor = '#F87171';
                }
                
                // Проверяем, изменился ли текст
                const currentText = loadingText.childNodes[0]?.textContent?.trim();
                if (currentText !== newText) {
                    // Плавное исчезновение
                    loadingText.style.opacity = '0';
                    setTimeout(() => {
                        loadingText.innerHTML = `${newText} <span class="timer" style="color: ${newTimerColor}; font-size: 14px; margin-left: 8px; transition: color 0.5s ease;">${seconds} сек</span>`;
                        // Плавное появление
                        loadingText.style.opacity = '1';
                    }, 1000);
                } else {
                    // Просто обновляем таймер без анимации
                    const timerSpan = loadingText.querySelector('.timer');
                    if (timerSpan) {
                        timerSpan.textContent = `${seconds} сек`;
                        timerSpan.style.color = newTimerColor;
                    }
                }
            }
        }
    }, 1000);

    // Возвращаем интервал для последующей очистки
    return timerInterval;
}

function formatMessage(text) {
    // Use new markdown renderer if available and working
    if (window.markdownRenderer && window.markdownRenderer.md) {
        try {
            console.log('📝 Using MarkdownRenderer for message');
            return window.markdownRenderer.render(text, { animate: false });
        } catch (err) {
            console.error('❌ MarkdownRenderer failed:', err);
        }
    } else {
        console.warn('⚠️ MarkdownRenderer not available, using fallback');
    }
    
    // Enhanced fallback formatting
    text = text.replace(/^\[REFUSAL\]\s*/i, '');
    text = text.replace(/^\[ANSWER\]\s*/i, '');
    text = text.replace(/^\[ASK\]\s*/i, '');
    
    
    // Basic markdown processing
    text = text
        // Headers
        .replace(/^### (.+)$/gm, '<h3>$1</h3>')
        .replace(/^## (.+)$/gm, '<h2>$1</h2>')
        .replace(/^# (.+)$/gm, '<h1>$1</h1>')
        // Bold and italic
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.+?)\*/g, '<em>$1</em>')
        // Lists
        .replace(/^- (.+)$/gm, '• $1')
        .replace(/^\d+\. (.+)$/gm, '<li>$1</li>')
        // Line breaks
        .replace(/\n{3,}/g, '\n\n');
    
    // Wrap in paragraphs
    let result = text.split('\n\n')
        .map(p => {
            p = p.trim();
            if (!p) return '';
            if (p.startsWith('<h') || p.startsWith('<li>')) return p;
            if (p.startsWith('•')) return `<ul><li>${p.substring(1).trim()}</li></ul>`;
            return `<p>${p}</p>`;
        })
        .join('\n');
    
    // Process citations DIRECTLY without placeholders
    result = result.replace(/\[(\d+)\]/g, (match, num) => {
        const citationHtml = `<a href="#custom-source-${num}" class="citation-link" onclick="scrollToCustomSource(${num}); return false;"><sup>[${num}]</sup></a>`;
        return citationHtml;
    });
    
    return result;
}

function scrollToBottom(instant = false) {
    const chat = document.getElementById('chat');
    if (!chat) return;
    
    if (instant) {
        // Мгновенный скролл для загрузки старых диалогов
        chat.scrollTop = chat.scrollHeight;
        return;
    }
    
    // Не скроллим если загружается диалог
    if (isLoadingConversation) return;
    
    scrollManager.scheduleScroll(() => {
        chat.scrollTo({
            top: chat.scrollHeight,
            behavior: 'smooth'
        });
    });
}

// Глобальная функция для скрытия оверлея
window.hideTransitionOverlay = function() {
    const transitionContainer = document.getElementById('chat-transition-container');
    if (transitionContainer) {
        transitionContainer.style.opacity = '0';
        setTimeout(() => {
            transitionContainer.style.display = 'none';
        }, 300);
    }
    isLoadingConversation = false;
}

// Новая функция для скролла к началу ответа AI
function scrollToAIResponse() {
    const chat = document.getElementById('chat');
    if (!chat) return;
    
    // Не скроллим если загружается диалог
    if (isLoadingConversation) return;
    
    scrollManager.scheduleScroll(() => {
        const messages = chat.querySelectorAll('.message.assistant, .message.ai');
        if (messages.length > 0) {
            const lastAIMessage = messages[messages.length - 1];
            const messageTop = lastAIMessage.offsetTop;
            const targetScroll = Math.max(0, messageTop - 30);
            
            chat.scrollTo({
                top: targetScroll,
                behavior: 'smooth'
            });
        }
    });
}

function showFeedbackModal() {
    document.getElementById('modal-overlay').style.display = 'block';
    document.getElementById('feedback-modal').style.display = 'block';
}

function hideFeedbackModal() {
    document.getElementById('modal-overlay').style.display = 'none';
    document.getElementById('feedback-modal').style.display = 'none';
    document.getElementById('feedback-email').value = '';
    document.getElementById('feedback-text').value = '';
}

// Функция для добавления сообщения в чат с анимациями
function addMessageToChat(pk, message, citations, sender) {
    const chat = document.getElementById('chat');
    const messageElement = document.createElement('div');
    
    // ВАЖНО: Никаких анимаций при загрузке диалогов - они вызывают прыжки!
    if (isLoadingConversation) {
        // При загрузке диалога - никаких анимаций
        messageElement.classList.add('message', sender);
    } else if (isInitialLoad && messagesLoaded < 3) {
        // Анимации только при первой загрузке страницы
        messageElement.classList.add('message', sender, 'message-initial');
        messagesLoaded++;
    } else {
        messageElement.classList.add('message', sender);
    }
    
    // After first real interaction, disable initial animations
    if (sender === 'human' && !isInitialLoad) {
        isInitialLoad = false;
    }

    // Генерируем уникальный message_id
    const shouldHideSources = message.trim().toLowerCase().startsWith('[refusal]') ||
                message.trim().toLowerCase().startsWith('[ask]');
    
    if (sender === 'human') {
        messageElement.innerHTML = `
            <div class="label">${sender === 'human' ? 'Вы' : 'Карманный консультант'}</div>
            <div class="message-bubble">
                ${formatMessage(message)}
            </div>
        `;
        chat.appendChild(messageElement);
    } else if (sender === 'assistant') {
        // Render assistant message WITHOUT typewriter animation
        messageElement.innerHTML = `
            <div class="label">Карманный консультант</div>
            <div class="message-bubble" id="bubble-${pk}">
                <div class="markdown-content"></div>
            </div>
        `;
        chat.appendChild(messageElement);
        
        // Render message directly without animation  
        const bubble = messageElement.querySelector(`#bubble-${pk}`);
        
        // Use markdown renderer if available, otherwise fallback
        if (window.markdownRenderer && window.markdownRenderer.md && bubble) {
            try {
                // Direct render without animation
                const rendered = window.markdownRenderer.render(message, { animate: false });
                const markdownContent = bubble.querySelector('.markdown-content');
                if (markdownContent) {
                    markdownContent.innerHTML = rendered;
                } else {
                    bubble.innerHTML = rendered;
                }
            } catch (err) {
                console.error('Markdown render failed:', err);
                if (bubble) {
                    bubble.innerHTML = formatMessage(message);
                }
            }
        } else {
            // Fallback rendering
            if (bubble) {
                bubble.innerHTML = formatMessage(message);
            }
        }
        
        // Add citations after rendering (hidden by default)
        if (!shouldHideSources && citations && citations.length > 0 && bubble) {
            const citationsHtml = displayCitations(citations, pk);
            bubble.insertAdjacentHTML('afterend', citationsHtml);
        }
        
        // Add feedback buttons
        if (bubble) {
            bubble.insertAdjacentHTML('afterend', `
            <div class="feedback-form">
                <span class="feedback-icon copy-message" onclick="copyMessageToClipboard('${pk}', '${escapeHtml(message).replace(/'/g, "\\'").replace(/\n/g, "\\n")}')" data-tooltip="Копировать ответ">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                        <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                        <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
                    </svg>
                </span>
                <span class="feedback-icon thumbs-up" onclick="sendFeedback('${pk}', 'good')" data-tooltip="Ответ полезен">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"></path>
                    </svg>
                </span>
                <span class="feedback-icon thumbs-down" onclick="showCommentForm('${pk}')" data-tooltip="Ответ не полезен">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h2.67A2.31 2.31 0 0 1 22 4v7a2.31 2.31 0 0 1-2.33 2H17"></path>
                    </svg>
                </span>
                ${citations && citations.length > 0 ? `
                <span class="sources-button-group" onclick="toggleSourcesDisplay('${pk}')" style="display: inline-flex; align-items: center; gap: 4px; cursor: pointer;">
                    <span class="feedback-icon sources-icon" data-tooltip="Показать источники">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                            <circle cx="11" cy="11" r="8"></circle>
                            <path d="m21 21-4.35-4.35"></path>
                        </svg>
                    </span>
                    <span class="sources-text">Источники (${citations.length})</span>
                </span>
                ` : ''}
                <div id="comment-form-${pk}" style="display:none;">
                    <textarea id="comment-${pk}" placeholder="Введите комментарий..."></textarea>
                    <button onclick="sendFeedback('${pk}', 'bad')">Отправить</button>
                </div>
            </div>
        `);
        }
    } else {
        // Unknown sender type
        console.error('Unknown sender type:', sender);
    }

    // Scroll based on message type (but skip during conversation loading)
    if (!isLoadingConversation) {
        if (sender === 'assistant') {
            // For AI messages, scroll to the beginning of the message
            scrollToAIResponse();
        } else {
            // For user messages or others, scroll to bottom
            scrollToBottom();
        }
    }
}

// Функция для предзагрузки диалога
function preloadConversation(chatId) {
    // Не предзагружаем текущий диалог, загружаемый диалог или уже кешированный
    if (chatId === currentConversationId || chatId === currentlyLoadingChatId || conversationCache.has(chatId)) {
        console.log(`⏭️ Пропускаем предзагрузку для диалога ${chatId} (текущий/загружается/в кеше)`);
        return;
    }
    
    // Отменяем предыдущий таймаут предзагрузки
    if (preloadTimeout) {
        clearTimeout(preloadTimeout);
    }
    
    // Задержка перед предзагрузкой (чтобы не загружать при быстром движении мыши)
    preloadTimeout = setTimeout(() => {
        fetch(`/chat/get_conversation_history/${chatId}/`, {
            method: 'GET',
            headers: {
                'X-CSRFToken': getCsrfTokenCommon()
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.messages) {
                // Сохраняем в кеш
                conversationCache.set(chatId, data);
                console.log(`Предзагружен диалог ${chatId}`);
                
                // Очищаем старые записи из кеша если их больше 5
                if (conversationCache.size > 5) {
                    const firstKey = conversationCache.keys().next().value;
                    conversationCache.delete(firstKey);
                }
            }
        })
        .catch(error => {
            console.error(`Ошибка предзагрузки диалога ${chatId}:`, error);
        });
    }, 300); // Задержка 300мс перед предзагрузкой
}

 function loadConversation(chatId) {
    console.log(`🔴 loadConversation вызвана для диалога ${chatId}`);
    console.trace('Стек вызова:');
    
    // Закрываем мобильное меню при выборе диалога
    if (window.innerWidth <= 768) {
        const panel = document.getElementById('conversations-panel');
        const overlay = document.getElementById('modal-overlay');
        if (panel && panel.classList.contains('visible')) {
            panel.classList.remove('visible');
            if (overlay) {
                overlay.style.display = 'none';
            }
        }
    }
    
    // Защита от двойной загрузки
    if (currentlyLoadingChatId === chatId) {
        console.log(`⚠️ Диалог ${chatId} уже загружается, пропускаем повторный вызов`);
        return;
    }
    
    currentlyLoadingChatId = chatId;
    
    // Отключаем анимацию для загрузки старых диалогов
    isInitialLoad = false;
    messagesLoaded = 999;
    
    const chat = document.getElementById('chat');
    
    // Проверяем кеш
    if (conversationCache.has(chatId)) {
        const data = conversationCache.get(chatId);
        console.log(`✨ Используем кешированный диалог ${chatId}`);
        processConversationData(chatId, data, chat);
        // Удаляем из кеша после использования
        conversationCache.delete(chatId);
        return;
    }
    
    console.log(`🌐 Загружаем диалог ${chatId} с сервера...`);
    // Если не в кеше - загружаем
    fetch(`/chat/get_conversation_history/${chatId}/`, {
        method: 'GET',
        headers: {
            'X-CSRFToken': getCsrfTokenCommon()
        }
    })
    .then(response => response.json())
    .then(data => {
        processConversationData(chatId, data, chat);
    })
    .catch(error => {
        console.error('Ошибка:', error);
        currentlyLoadingChatId = null; // Сбрасываем флаг при ошибке
        alert('Произошла ошибка при загрузке диалога.');
    });
}

function processConversationData(chatId, data, chat) {
        if (data.messages) {
            // Обновляем текущий диалог
            console.log('🔵 processConversationData вызвана для диалога:', chatId);
            console.log('📊 Данные диалога:', data);
            console.log('📋 Количество сообщений в чате ДО очистки:', chat.children.length);
            console.log('📏 Высота контента ДО очистки:', chat.scrollHeight);
            console.log('📍 Позиция скролла ДО очистки:', chat.scrollTop);
            
            currentChatId = chatId;
            currentConversationId = chatId;
            
            is_expert = data.is_expert || false;
            console.log(`Загружен диалог ${chatId}, режим: ${is_expert ? 'ЭКСПЕРТНЫЙ' : 'ОБЫЧНЫЙ'}`);
            
            // КРИТИЧЕСКИЙ МОМЕНТ: Блокируем ВСЕ до очистки
            isLoadingConversation = true;
            scrollManager.isScrolling = true;
            
            // Сохраняем текущие размеры для отладки
            const oldHeight = chat.scrollHeight;
            const oldScroll = chat.scrollTop;
            
            // Очищаем чат
            console.log('🗑️ Очищаем чат...');
            chat.innerHTML = '';
            
            // ВАЖНО: Принудительный сброс скролла
            chat.scrollTop = 0;
            chat.scrollLeft = 0;
            
            // Форсируем reflow для гарантии применения изменений
            void chat.offsetHeight;
            
            console.log('📋 Количество сообщений в чате ПОСЛЕ очистки:', chat.children.length);
            console.log('📏 Высота контента ПОСЛЕ очистки:', chat.scrollHeight);
            console.log('📍 Позиция скролла ПОСЛЕ очистки:', chat.scrollTop);
            
            // Добавляем все сообщения
            console.log(`➕ Начинаем добавлять ${data.messages.length} сообщений`);
            
            data.messages.forEach((msg, index) => {
                console.log(`  📝 Добавляем сообщение ${index + 1}/${data.messages.length}, длина: ${msg.content.length}`);
                addMessageToChat(msg.pk, msg.content, msg.citations, msg.is_user ? 'human' : 'assistant');
            });
            
            // Меняем плейсхолдер если есть сообщения
            const messageInput = document.getElementById('message');
            if (messageInput && data.messages.length > 0) {
                messageInput.placeholder = 'Ответить консультанту';
            }
            
            console.log('✅ Все сообщения добавлены, в чате сейчас:', chat.children.length, 'элементов');
            console.log('📏 Новая высота контента:', chat.scrollHeight);
            
            // Используем более надежный метод для ожидания рендеринга
            const performFinalScroll = () => {
                console.log('🎯 Выполняем финальный скролл');
                console.log('📏 Финальная высота контента:', chat.scrollHeight);
                console.log('📍 Текущая позиция скролла:', chat.scrollTop);
                
                const assistantMessages = chat.querySelectorAll('.message.assistant');
                console.log(`📜 Найдено ${assistantMessages.length} сообщений AI`);
                
                if (assistantMessages.length > 0) {
                    const lastAssistantMessage = assistantMessages[assistantMessages.length - 1];
                    const messageTop = lastAssistantMessage.offsetTop;
                    
                    console.log(`🎯 Цель скролла - последнее AI сообщение на позиции: ${messageTop}`);
                    
                    // Используем прямую установку scrollTop вместо scrollIntoView
                    const targetScroll = Math.max(0, messageTop - 20);
                    chat.scrollTop = targetScroll;
                    
                    console.log(`📍 Установлена позиция скролла: ${chat.scrollTop}`);
                } else {
                    // Если нет AI сообщений, скроллим в конец
                    chat.scrollTop = chat.scrollHeight;
                    console.log(`📍 Скролл в конец: ${chat.scrollTop}`);
                }
                
                // Финальная проверка позиции
                setTimeout(() => {
                    console.log(`🔍 Проверка финальной позиции: ${chat.scrollTop}`);
                    if (Math.abs(chat.scrollTop - (assistantMessages.length > 0 ? Math.max(0, assistantMessages[assistantMessages.length - 1].offsetTop - 20) : chat.scrollHeight)) > 5) {
                        console.warn('⚠️ Позиция скролла изменилась после установки!');
                    }
                }, 50);
                
                // Сбрасываем флаги
                isLoadingConversation = false;
                currentlyLoadingChatId = null;
                scrollManager.isScrolling = false;
                console.log('🏁 Загрузка диалога завершена');
            };
            
            // Ждем два цикла рендеринга для гарантии
            requestAnimationFrame(() => {
                requestAnimationFrame(() => {
                    // Дополнительная задержка для markdown рендерера
                    setTimeout(performFinalScroll, 50);
                });
            });
            
            // Подсвечиваем активный диалог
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
        } else {
            alert('Не удалось загрузить диалог.');
        }
}

function startNewChat(is_expert_chat) {
    console.log("Starting new chat...");
    is_expert = is_expert_chat;
    currentConversationId = null;
    currentMessages = [];
    
    // Сбрасываем плейсхолдер на начальный
    const messageInput = document.getElementById('message');
    if (messageInput) {
        messageInput.placeholder = 'Задайте юридический вопрос';
    }
    
    // Reset animation flags for new chat
    isInitialLoad = true;
    messagesLoaded = 0;

    console.log("Reset conversation state:", {
        messagesCount: currentMessages.length,
        conversationId: currentConversationId,
        expertMode: is_expert
    });

    document.querySelectorAll('.conversation-item').forEach(item => {
        item.classList.remove('active');
        // Удаляем инлайн стили, чтобы работали CSS классы
        item.style.removeProperty('background');
    });

    // Different welcome messages based on mode
    let welcomeMessage;
    if (is_expert) {
        welcomeMessage = `
            <div class="message assistant">
                <div class="label">Карманный консультант <span style="background: linear-gradient(135deg, #1E7B7B, #2BA5A0); color: white; padding: 2px 6px; border-radius: 4px; font-size: 10px; margin-left: 8px;">ALPHA</span></div>
                <div class="message-bubble">
                    <p>Добро пожаловать в экспертный режим консультации! В этом режиме я буду:</p>
                    <ul style="margin: 10px 0; padding-left: 20px;">
                        <li>Задавать уточняющие вопросы для полного понимания ситуации</li>
                        <li>Проводить глубокий анализ с учетом всех нюансов</li>
                        <li>Предоставлять развернутые экспертные заключения</li>
                    </ul>
                    <p style="color: #2BA5A0; margin-top: 10px;">Для стабильной работы рекомендуется использовать стандартный режим. Экспертный режим находится на стадии тестирования.</p>
                    <p style="margin-top: 15px;">Опишите вашу правовую ситуацию, и я помогу вам разобраться.</p>
                </div>
            </div>
        `;
    } else {
        welcomeMessage = `
            <div class="message assistant">
                <div class="label">Карманный консультант</div>
                <div class="message-bubble">Здравствуйте! Ответ на какой юридический вопрос Вас интересует?</div>
            </div>
        `;
    }
    
    document.getElementById('chat').innerHTML = welcomeMessage;

    updateConversationsList();
}

async function sendMessage(event) {
    event.preventDefault();
    console.log('=== НАЧАЛО ОТПРАВКИ СООБЩЕНИЯ ===');

    const messageInput = document.getElementById('message');
    const message = messageInput.value.trim();
    if (!message) return;

    console.log('Состояние перед отправкой:', {
        conversationId: currentConversationId,
        messagesCount: currentMessages.length,
        isNewConversation: currentConversationId === null,
        is_expert: is_expert,
    });

    messageInput.blur();
    
    // Блокируем кнопку отправки на время обработки
    const sendButton = document.querySelector('.chatgpt-send-button');
    if (sendButton) {
        sendButton.disabled = true;
    }
    
    const chat = document.getElementById('chat');
    chat.innerHTML += `
        <div class="message human">
            <div class="label">Вы</div>
            <div class="message-bubble">${message}</div>
        </div>
    `;
    currentMessages.push({ role: 'user', content: message });
    messageInput.value = '';
    // Сброс высоты textarea для новой формы
    if (messageInput.tagName === 'TEXTAREA') {
        messageInput.style.height = '24px';
        // Меняем плейсхолдер после первого сообщения
        messageInput.placeholder = 'Ответить консультанту';
    }
    // Убираем активное состояние кнопки после отправки
    if (sendButton) {
        sendButton.classList.remove('active');
    }
    scrollToBottom();
    
    // Disable initial animations after first user interaction
    isInitialLoad = false;

    const payload = {
        messages: currentMessages,
        is_expert: is_expert,
        settings: { max_tokens: 4096, temperature: 0.7 }
    };

    if (currentConversationId != null) {
        payload.conversation_id = currentConversationId;
        console.log('Отправляем с существующим conversation_id:', currentConversationId);
    } else {
        console.log('Отправляем без conversation_id - будет создан новый диалог');
    }

    console.log('Финальный payload:', JSON.stringify(payload, null, 2));

    const typingInterval = showTypingIndicator();
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

    try {
        const response = await fetchWithTimeout(baseUrl + '/chat/send_message/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify(payload)
        }, 120000); // 120 seconds timeout для долгих AI запросов

        console.log('Response status:', response.status);
        console.log('Response ok:', response.ok);
        
        if (!response.ok) {
            let errorData;
            try {
                errorData = await response.json();
            } catch (e) {
                errorData = { error: `HTTP ${response.status}: ${response.statusText}` };
            }
            clearInterval(typingInterval);
            document.getElementById('typing')?.remove();
            throw new Error(errorData.error || errorData.content || `Ошибка сервера: ${response.status}`);
        }

        const data = await response.json();
        console.log('Ответ сервера:', data);
        console.log('📚 Citations received:', data.citations);
        console.log('📝 Content received:', data.content ? data.content.substring(0, 200) + '...' : 'No content');
        
        // Проверяем наличие content в ответе
        if (!data.content && !data.assistant_message) {
            throw new Error('Сервер не вернул текст ответа. Получен ответ: ' + JSON.stringify(data));
        }
        
        // Используем content или assistant_message
        const responseContent = data.content || data.assistant_message;

        // Сохраняем conversation_id
        if (data.conversation_id) {
            const isNewConversation = currentConversationId === null;
            if (isNewConversation) {
                console.log('Получен новый conversation_id:', data.conversation_id);
            } else if (currentConversationId !== data.conversation_id) {
                console.warn('Conversation ID изменился:', {
                    old: currentConversationId,
                    new: data.conversation_id
                });
            }
            currentConversationId = data.conversation_id;
            
            // Если это новый чат, обновляем список и выделяем его
            if (isNewConversation) {
                // Обновляем список чатов
                await updateConversationsList();
                
                // Выделяем новый чат как активный
                setTimeout(() => {
                    document.querySelectorAll('.conversation-item').forEach(item => {
                        item.classList.remove('active');
                        item.style.removeProperty('background');
                    });
                    
                    const newChatItem = document.getElementById(currentConversationId) || 
                                      document.querySelector(`[data-id="${currentConversationId}"]`);
                    if (newChatItem) {
                        newChatItem.classList.add('active');
                        console.log('Новый чат выделен как активный:', currentConversationId);
                    }
                }, 100); // Небольшая задержка чтобы DOM успел обновиться
            }
        }

        clearInterval(typingInterval);
        document.getElementById('typing')?.remove();
        
        // Разблокируем кнопку отправки
        const sendBtn = document.querySelector('.chatgpt-send-button');
        if (sendBtn) {
            sendBtn.disabled = false;
        }

        const assistantMessage = {
            role: 'assistant',
            content: responseContent,
            citations: data.citations
        };
        currentMessages.push(assistantMessage);

        const shouldHideSources = responseContent.trim().toLowerCase().startsWith('[refusal]') ||
                                 responseContent.trim().toLowerCase().startsWith('[ask]');

        // Generate unique ID for this message
        const messageId = data.assistant_message_id || data.message_id || `msg_${Date.now()}`;
        
        chat.innerHTML += `
            <div class="message assistant">
                <div class="label">Карманный консультант</div>
                <div class="message-bubble">${formatMessage(responseContent)}</div>
                ${!shouldHideSources && data.citations?.length > 0 ? displayCitations(data.citations, messageId) : ''}
                <div class="feedback-form">
                    <span class="feedback-icon copy-message" onclick="copyMessageToClipboard('${messageId}', '${responseContent.replace(/'/g, "\\'").replace(/\n/g, "\\n").replace(/"/g, "&quot;")}')" data-tooltip="Копировать ответ">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                            <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
                        </svg>
                    </span>
                    <span class="feedback-icon thumbs-up" onclick="sendFeedback('${messageId}', 'good')" data-tooltip="Ответ полезен">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"></path>
                        </svg>
                    </span>
                    <span class="feedback-icon thumbs-down" onclick="showCommentForm('${messageId}')" data-tooltip="Ответ не полезен">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h2.67A2.31 2.31 0 0 1 22 4v7a2.31 2.31 0 0 1-2.33 2H17"></path>
                        </svg>
                    </span>
                    ${data.citations && data.citations.length > 0 ? `
                    <span class="sources-button-group" onclick="toggleSourcesDisplay('${messageId}')" style="display: inline-flex; align-items: center; gap: 4px; cursor: pointer;">
                        <span class="feedback-icon sources-icon" data-tooltip="Показать источники">
                            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                                <circle cx="11" cy="11" r="8"></circle>
                                <path d="m21 21-4.35-4.35"></path>
                            </svg>
                        </span>
                        <span class="sources-text">Источники (${data.citations.length})</span>
                    </span>
                    ` : ''}
                    <div id="comment-form-${messageId}" style="display:none;">
                        <textarea id="comment-${messageId}" placeholder="Введите комментарий..."></textarea>
                        <button onclick="sendFeedback('${messageId}', 'bad')">Отправить</button>
                    </div>
                </div>
            </div>
        `;

        scrollToAIResponse();
        updateConversationsList();

    } catch (error) {
        console.error('Ошибка при отправке:', error);
        console.error('Error type:', error.name);
        console.error('Error message:', error.message);
        console.error('Error stack:', error.stack);
        
        clearInterval(typingInterval);
        document.getElementById('typing')?.remove();
        
        // Разблокируем кнопку отправки
        const sendBtn = document.querySelector('.chatgpt-send-button');
        if (sendBtn) {
            sendBtn.disabled = false;
        }
        
        let errorMessage = 'Произошла ошибка при отправке сообщения.';
        let errorDetails = '';
        
        // Детализированные сообщения об ошибках
        if (error.message.includes('timeout') || error.message.includes('Timeout')) {
            errorMessage = 'Превышено время ожидания ответа';
            errorDetails = 'Возможные причины: сервис Perplexity перегружен или запрос слишком сложный. Попробуйте упростить вопрос или повторить позже.';
        } else if (error.message.includes('DNS') || error.message.includes('resolve')) {
            errorMessage = 'Проблема с соединением';
            errorDetails = 'Проверьте интернет-подключение и настройки VPN/прокси.';
        } else if (error.message.includes('limit') || error.message.includes('лимит')) {
            errorMessage = 'Достигнут лимит запросов';
            errorDetails = 'Проверьте ваш текущий тариф в профиле или используйте промокод CFU для получения дополнительных запросов.';
        } else if (error.message.includes('недоступен')) {
            errorMessage = 'Сервис временно недоступен';
            errorDetails = 'Мы уже работаем над решением проблемы. Попробуйте повторить запрос через несколько минут.';
        } else if (error.message.includes('500') || error.message.includes('502') || error.message.includes('503')) {
            errorMessage = 'Ошибка сервера';
            errorDetails = `Код ошибки: ${error.message}. Проблема на стороне сервера, попробуйте повторить позже.`;
        } else if (error.message.includes('429')) {
            errorMessage = 'Слишком много запросов';
            errorDetails = 'Превышен лимит частоты запросов. Подождите несколько секунд перед повтором.';
        } else {
            errorDetails = `Техническая информация: ${error.message}`;
        }
        
        chat.innerHTML += `
            <div class="message assistant error-message">
                <div class="label">Карманный консультант</div>
                <div class="message-bubble error-bubble" style="
                    background: linear-gradient(135deg, rgba(239, 68, 68, 0.05), rgba(239, 68, 68, 0.1));
                    border: 1px solid rgba(239, 68, 68, 0.2);
                    padding: 15px 20px;
                    border-radius: 12px;
                ">
                    <div style="font-weight: 600; color: #EF4444; margin-bottom: 8px; font-size: 16px;">
                        ${errorMessage}
                    </div>
                    ${errorDetails ? `<div style="color: #9CA3AF; font-size: 14px; line-height: 1.5; margin-bottom: 12px;">${errorDetails}</div>` : ''}
                    <button onclick="retryLastMessage()" class="retry-button" style="
                        background: linear-gradient(135deg, #6366F1, #8B5CF6);
                        color: white;
                        border: none;
                        padding: 10px 20px;
                        border-radius: 8px;
                        cursor: pointer;
                        font-size: 14px;
                        font-weight: 500;
                        transition: all 0.3s ease;
                        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                    " onmouseover="this.style.transform='translateY(-1px)'; this.style.boxShadow='0 4px 8px rgba(99,102,241,0.3)'" 
                       onmouseout="this.style.transform='translateY(0)'; this.style.boxShadow='0 2px 4px rgba(0,0,0,0.1)'">
                        Повторить попытку
                    </button>
                </div>
            </div>
        `;
        scrollToBottom();
    }
}

async function updateConversationsList() {
    try {
        const response = await fetch(baseUrl, {
            method: 'GET',
            headers: {
                'Accept': 'text/html'
            }
        });

        const html = await response.text();
        const parser = new DOMParser();
        const doc = parser.parseFromString(html, 'text/html');

        const conversationsList = doc.querySelector('.conversations-list');
        if (conversationsList) {
            document.querySelector('.conversations-list').innerHTML = conversationsList.innerHTML;
            // Обработчики уже установлены через делегирование в DOMContentLoaded
        }
    } catch (error) {
        console.error('Ошибка обновления списка диалогов:', error);
    }
}

// ====== НОВАЯ ФУНКЦИОНАЛЬНОСТЬ ДЛЯ ChatGPT-STYLE ФОРМЫ ======

// Функция авто-ресайза textarea
function autoResizeTextarea(textarea) {
    // Сбрасываем высоту чтобы получить правильный scrollHeight
    textarea.style.height = '24px';
    // Устанавливаем новую высоту если контент больше
    if (textarea.scrollHeight > 24) {
        textarea.style.height = Math.min(textarea.scrollHeight, 200) + 'px';
    }
}

// Инициализация textarea при загрузке
const messageTextarea = document.getElementById('message');
if (messageTextarea) {
    // Авто-ресайз при вводе текста
    messageTextarea.addEventListener('input', function() {
        autoResizeTextarea(this);
        
        // Обновляем состояние кнопки отправки
        const sendButton = document.querySelector('.chatgpt-send-button');
        if (sendButton) {
            if (this.value.trim()) {
                sendButton.classList.add('active');
            } else {
                sendButton.classList.remove('active');
            }
        }
    });
    
    // Обработка Enter для отправки (Shift+Enter для новой строки)
    messageTextarea.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage(e);
        }
    });
    
    // Сброс высоты после отправки
    messageTextarea.addEventListener('message-sent', function() {
        this.style.height = 'auto';
    });
}

// Обработчик для кнопки отправки
const sendButton = document.querySelector('.chatgpt-send-button');
if (sendButton) {
    sendButton.addEventListener('click', sendMessage);
}

// Удалено - дублирующий обработчик

document.getElementById('modal-overlay').addEventListener('click', hideFeedbackModal);

window.applyPromoInProfile = function() {
    const promoCode = document.getElementById('profile-promo-code-input').value.trim();
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;
    if (!promoCode) {
        showPromoErrorInProfile('Введите промокод');
        return;
    }
    if (!['CFU', 'CFUNALOG', 'CFUGROUP', 'CFUPROMO'].includes(promoCode)) {
        showPromoErrorInProfile('Неверный промокод.', false);
        return;
    }

    try {
        fetch(baseUrl + '/users/apply_promo/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken
                },
                body: JSON.stringify({ promo_code: promoCode })
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    showPromoErrorInProfile('Промокод активирован!', true);
                    sessionStorage.setItem('promoCode', promoCode);

                    // Обновляем отображение промокода в профиле
                    const promoCodeElement = document.getElementById('profile-promo-code');
                    promoCodeElement.textContent = promoCode;

                    // Очищаем поле ввода
                    document.getElementById('profile-promo-code-input').value = '';
                } else {
                    showPromoErrorInProfile(data.message || 'Ошибка применения промокода. Попробуйте позже.', false);
                }
            })
            .catch(error => {
                console.error('Ошибка при отправке запроса:', error);
                showPromoErrorInProfile('Ошибка соединения с сервером. Попробуйте позже.', false);
            });
    } catch (error) {
        console.error('Ошибка при отправке запроса:', error);
        showPromoErrorInProfile('Ошибка соединения с сервером. Попробуйте позже.', false);
    }
}

function showPromoErrorInProfile(message, isSuccess = false) {
    const errorDiv = document.getElementById('profile-promo-error');
    errorDiv.textContent = message;
    if (isSuccess) {
        errorDiv.className = 'modal-success';
    } else {
        errorDiv.className = 'modal-error';
    }
    errorDiv.style.display = 'block';

    setTimeout(() => {
        errorDiv.style.display = 'none';
    }, 5000);
}

document.addEventListener('DOMContentLoaded', function() {
    // Добавляем стили для всего нашего кастомного блока
    const style = document.createElement('style');
    style.textContent = `
        /* Стили для блока источников */
        .custom-sources-container {
            margin-top: 20px;
            padding: 15px;
            background: rgba(0, 0, 0, 0.2);
            border-radius: 10px;
        }

        .custom-sources-title {
            font-size: 16px;
            font-weight: bold;
            margin-bottom: 12px;
            color: #E2E8F0;
        }

        .custom-sources-list {
            display: flex;
            flex-direction: column;
            gap: 10px;
        }

        .custom-source-item {
            display: flex;
            padding: 5px 8px;
            border-radius: 6px;
            transition: background-color 0.3s;
        }

        .custom-source-item:hover {
            background: rgba(255, 255, 255, 0.1);
        }

        .custom-hidden-source {
            display: none;
        }

        .custom-source-number {
            color: #94A3B8;
            margin-right: 8px;
            flex-shrink: 0;
        }

        .custom-source-link {
            color: #93C5FD;
            text-decoration: none;
            word-break: break-all;
        }

        .custom-source-link:hover {
            text-decoration: underline;
        }

        /* Стили для кнопки "Показать все источники" */
        .custom-show-more {
            margin-top: 10px;
            display: flex;
            justify-content: flex-start;
        }

        /* Стили для кнопки перенесены в chat.css */
        /*
        .custom-show-more-btn {
            // Стили в chat.css
        }
        */

        /* Hover стили тоже в chat.css */

        /* Стили для ссылок в тексте */
        .custom-source-ref {
            color: #93C5FD;
            text-decoration: none;
            font-weight: bold;
        }

        .custom-source-ref:hover {
            text-decoration: underline;
        }

        /* Стили для формы промокода в профиле */
        .promo-input-container {
            margin-top: 20px;
            margin-bottom: 20px;
        }

        .promo-input-container h4 {
            margin: 0 0 10px 0;
            font-size: 16px;
            color: var(--text);
        }

        #profile-modal .modal-buttons {
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }

        #profile-modal .modal-buttons button {
            flex: 1;
            min-width: 120px;
            text-align: center;
            justify-content: center;
        }

        /* Стили для кнопок в профиле */
        #profile-modal .modal-buttons .primary-button,
        #profile-modal .modal-buttons .secondary-button {
            display: flex;
            align-items: center;
            justify-content: center;
            text-align: center;
        }

    `;
    document.head.appendChild(style);

    // Добавляем глобальную функцию для переключения источников
    window.toggleCustomSources = toggleCustomSources;
    window.scrollToCustomSource = scrollToCustomSource;

    // Остальные обработчики
    const messageInput = document.getElementById('message');
    if (messageInput) {
        messageInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') sendMessage();
        });
    }

    const sendButton = document.querySelector('.send-button');
    if (sendButton) {
        sendButton.addEventListener('click', sendMessage);
    }

    const modalOverlay = document.getElementById('modal-overlay');
    if (modalOverlay) {
        modalOverlay.addEventListener('click', hideFeedbackModal);
    }

    document.getElementById('chat').addEventListener('click', function(e) {
        if (!e.target.closest('#message') && !e.target.closest('.send-button')) {
            document.getElementById('message').blur();
        }
    });

    document.addEventListener('click', function(e) {
        if (!e.target.closest('.input-container') && !e.target.closest('#message')) {
            document.getElementById('message').blur();
        }
    });

    // Делегирование событий для элементов conversation-item
    const conversationsList = document.querySelector('.conversations-list');
    if (conversationsList) {
        // Клик для загрузки диалога
        conversationsList.addEventListener('click', function(e) {
            const item = e.target.closest('.conversation-item');
            if (item) {
                const conversationId = item.getAttribute('data-id') || item.id;
                if (conversationId) {
                    loadConversation(conversationId);
                }
            }
        });
        
        // Наведение для предзагрузки
        conversationsList.addEventListener('mouseenter', function(e) {
            const item = e.target.closest('.conversation-item');
            if (item) {
                const conversationId = item.getAttribute('data-id') || item.id;
                if (conversationId) {
                    preloadConversation(conversationId);
                }
            }
        }, true);
        
        // Отмена предзагрузки при уходе курсора
        conversationsList.addEventListener('mouseleave', function(e) {
            const item = e.target.closest('.conversation-item');
            if (item && preloadTimeout) {
                clearTimeout(preloadTimeout);
                preloadTimeout = null;
            }
        }, true);
    }

    // Запускаем новый чат при загрузке
    startNewChat(is_expert_chat=false);
    
    // Добавляем обработчик для iOS клавиатуры
    if (/iPhone|iPad|iPod/.test(navigator.userAgent)) {
        window.addEventListener('resize', () => {
            // При изменении размера viewport (открытие клавиатуры)
            setTimeout(scrollToBottom, 300);
        });
        
        // Добавляем обработчик фокуса на поле ввода
        const messageInput = document.getElementById('message');
        if (messageInput) {
            messageInput.addEventListener('focus', () => {
                setTimeout(() => {
                    scrollToBottom();
                }, 500);
            });
        }
    }

    // Глобальные функции для работы с модальным окном обратной связи
    window.showFeedbackModal = function() {
        document.getElementById('modal-overlay').style.display = 'block';
        document.getElementById('feedback-modal').style.display = 'block';
    }

    window.hideFeedback = function() {
        document.getElementById('modal-overlay').style.display = 'none';
        document.getElementById('feedback-modal').style.display = 'none';
        document.getElementById('feedback-email').value = '';
        document.getElementById('feedback-text').value = '';
    }

submitFeedback = async function() {
        const form = document.getElementById('feedback-form');
        if (!form) {
            console.error(`Форма с id="${formId}" не найдена`);
            return null;
        }

        const csrfToken = form.querySelector('[name="csrfmiddlewaretoken"]').value;

        const email = document.getElementById('feedback-email').value.trim();
        const feedback = document.getElementById('feedback-text').value.trim();
        const successBox = document.querySelector('.feedback-success');
        const errorBox = document.querySelector('.feedback-error') || document.createElement('div');

        if (!email || !feedback) {
            alert('Пожалуйста, заполните все поля');
            return;
        }

        console.log(csrfToken);
        if (!csrfToken) {
            alert('Не удалось получить CSRF-токен');
            return;
        }

        try {
            const response = await fetchWithTimeout('/users/submit_feedback/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken,
                    'Accept': 'application/json'
                },
                body: JSON.stringify({
                    'email': email,
                    'feedback': feedback}
                )
            }, 15000); // 15 seconds timeout

            const result = await response.json();

            // Скрываем модальное окно
            document.getElementById('feedback-modal').style.display = 'none';
            document.getElementById('modal-overlay').style.display = 'none';

            // Показываем сообщение об успехе или ошибке
            if (result.status === 'success') {
                successBox.style.display = 'block';
                setTimeout(() => successBox.style.display = 'none', 3000);
            } else {
                errorBox.className = 'feedback-error';
                errorBox.textContent = result.message || 'Ошибка при отправке отзыва';
                errorBox.style.display = 'block';
                document.querySelector('.modal-buttons').prepend(errorBox);
                setTimeout(() => errorBox.style.display = 'none', 5000);
            }

            // Очищаем поля
            document.getElementById('feedback-email').value = '';
            document.getElementById('feedback-text').value = '';

        } catch (error) {
            console.error('Ошибка:', error);
            alert('Произошла ошибка при отправке отзыва.');
        }
    };

window.showCommentForm =  function showCommentForm(messageId) {
    console.log('Функция showCommentForm вызвана');
    const commentForm = document.getElementById(`comment-form-${messageId}`);
    if (commentForm) {
        if (commentForm.style.display === 'none' || commentForm.style.display === '') {
            commentForm.style.display = 'flex';
            commentForm.style.flexDirection = 'column';
        } else {
            commentForm.style.display = 'none';
        }
    } else {
        console.log('Форма комментариев не найдена');
    }
}


   document.addEventListener('DOMContentLoaded', () => {
        const autoSubscriptionForm = document.getElementById('auto-subscription-form');
        if (autoSubscriptionForm) {
            autoSubscriptionForm.addEventListener('submit', async (event) => {
                event.preventDefault();
                // Получаем CSRF-токен из формы
                const csrfToken =  autoSubscriptionForm.querySelector('[name="csrfmiddlewaretoken"]').value;
                // Получаем действие (включение/отключение)
                const action = autoSubscriptionForm.querySelector('[name="action"]').value;
                try {
                    // Отправляем POST-запрос на сервер
                    console.log('Отправляем запрос на сервер');
                    const response = await fetch('/users/manage_auto_subscription/', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'X-CSRFToken': csrfToken
                        },
                        body: JSON.stringify({
                            action: action
                        })
                    });
                    if (!response.ok) {
                        throw new Error('Ошибка при обработке запроса');
                    }
                    const data = await response.json();
                    alert(data.message || 'Настройки автопродления успешно обновлены.');
                    // Обновляем текст кнопки
                    const button = autoSubscriptionForm.querySelector('button');
                    if (action === 'disable_auto_subscription') {
                        button.textContent = 'Включить автопродление';
                        autoSubscriptionForm.querySelector('[name="action"]').value = 'enable_auto_subscription';
                    } else {
                        button.textContent = 'Отключить автопродление';
                        autoSubscriptionForm.querySelector('[name="action"]').value = 'disable_auto_subscription';
                    }
                } catch (error) {
                    console.error('Ошибка:', error);
                    alert('Произошла ошибка при обновлении настроек автопродления.');
                }
            });
        }
    });



    // Функции для работы с профилем
    window.showProfile = function() {
        console.log('Профиль открывается...');
        console.log('Промокод из sessionStorage:', sessionStorage.getItem('promoCode'));

        document.getElementById('profile-modal').style.display = 'block';
        document.getElementById('modal-overlay').style.display = 'block';

        // Получаем промокод из sessionStorage
        const promoCode = sessionStorage.getItem('promoCode');

        // Находим элемент, где нужно отобразить промокод
        const promoCodeElement = document.getElementById('profile-promo-code');

        // Отображаем промокод, или "Нет" если его нет
        promoCodeElement.textContent = (promoCode === null || promoCode === undefined || promoCode === 'null') ? 'Нет' : promoCode;
    }

    window.hideProfile = function() {
        document.getElementById('profile-modal').style.display = 'none';
        document.getElementById('modal-overlay').style.display = 'none';
    }

    window.logout = function() {
        window.location.href = baseUrl + '/users/logout/';
    }

    // Функции для работы с промокодом
    window.enterPromo = function() {
        // Открываем профиль вместо отдельного окна
        showProfile();

        // Ставим фокус на поле ввода промокода в профиле
        setTimeout(() => {
            const promoInput = document.getElementById('profile-promo-code-input');
            if (promoInput) {
                promoInput.focus();
            }
        }, 100);
    }

    window.hidePromo = function() {
        document.getElementById('promo-modal').style.display = 'none';
        document.getElementById('modal-overlay').style.display = 'none';
        document.getElementById('promo-code').value = '';
    }

    window.showPromoError = function(message, isSuccess = false) {
        const errorDiv = document.getElementById('promo-error');
        errorDiv.textContent = message;
        if (isSuccess) {
            errorDiv.className = 'modal-success';
        } else {
            errorDiv.className = 'modal-error';
        }
        errorDiv.style.display = 'block';

        setTimeout(() => {
            errorDiv.style.display = 'none';
        }, 5000);
    }

    window.applyPromo = async function() {
        const promoCode = document.getElementById('promo-code').value.trim();
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;
        if (!promoCode) {
            showPromoError('Введите промокод');
            return;
        }
        if (!['CFU', 'CFUNALOG', 'CFUGROUP', 'CFUPROMO'].includes(promoCode)) {
            showPromoError('Неверный промокод.', false);
            return;
        }

        try {
            const response = await fetch(baseUrl + '/users/apply_promo/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken
                },
                body: JSON.stringify({ promo_code: promoCode })
            });

            const data = await response.json();
            console.log(data);
            if (response.ok && data.status === 'success') {
                showPromoError('Промокод активирован!', true);
                sessionStorage.setItem('promoCode', promoCode);
                setTimeout(() => {
                    hidePromo();
                    showProfile();
                }, 3000);
            } else {
                showPromoError(data.message || 'Ошибка применения промокода. Попробуйте позже.', false);
            }

        } catch (error) {
            console.error('Ошибка при отправке запроса:', error);
            showPromoError('Ошибка соединения с сервером. Попробуйте позже.', false);
        }
    }

    // Функции для работы с тарифами
    window.upgradeToPro = function() {
        document.getElementById('pro-modal').style.display = 'block';
        document.getElementById('modal-overlay').style.display = 'block';
    }

    window.hidePro = function() {
        document.getElementById('pro-modal').style.display = 'none';
        document.getElementById('modal-overlay').style.display = 'none';
    }

});

// Функции для открытия и закрытия модальных окон
    function showProfile() {
        document.getElementById('profile-modal').style.display = 'block';
        document.getElementById('modal-overlay').style.display = 'block';
    }

    function hideProfile() {
        document.getElementById('profile-modal').style.display = 'none';
        document.getElementById('modal-overlay').style.display = 'none';
    }

    function upgradeToPro() {
        document.getElementById('pro-modal').style.display = 'block';
        document.getElementById('modal-overlay').style.display = 'block';
    }

    function hidePro() {
        document.getElementById('pro-modal').style.display = 'none';
        document.getElementById('modal-overlay').style.display = 'none';
    }

    function enterPromo() {
        document.getElementById('promo-modal').style.display = 'block';
        document.getElementById('modal-overlay').style.display = 'block';
    }

    function hidePromo() {
        document.getElementById('promo-modal').style.display = 'none';
        document.getElementById('modal-overlay').style.display = 'none';
    }

    function showFeedbackModal() {
        document.getElementById('feedback-modal').style.display = 'block';
        document.getElementById('modal-overlay').style.display = 'block';
    }

    function hideFeedback() {
        document.getElementById('feedback-modal').style.display = 'none';
        document.getElementById('modal-overlay').style.display = 'none';
    }

    // Функция для получения CSRF-токена из формы
    function getCsrfTokenCommon() {
        const form = document.querySelector('form');
        return form.querySelector('[name="csrfmiddlewaretoken"]').value;
    }

// Copy table to clipboard
window.copyTableToClipboard = function(tableId) {
    const tableContainer = document.querySelector(`[data-table-id="${tableId}"]`);
    if (!tableContainer) {
        console.error('Table not found:', tableId);
        return;
    }
    
    const table = tableContainer.querySelector('table');
    if (!table) {
        console.error('Table element not found in container');
        return;
    }
    
    // Convert table to text format
    let tableText = '';
    const rows = table.querySelectorAll('tr');
    
    rows.forEach((row, rowIndex) => {
        const cells = row.querySelectorAll('th, td');
        const rowText = Array.from(cells).map(cell => cell.textContent.trim()).join('\t');
        tableText += rowText + '\n';
    });
    
    // Copy to clipboard
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(tableText)
            .then(() => {
                // Update button to show success
                const button = tableContainer.parentElement.querySelector('.table-copy-button');
                if (button) {
                    const originalHtml = button.innerHTML;
                    button.classList.add('copied');
                    button.innerHTML = `
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="20 6 9 17 4 12"></polyline>
                        </svg>
                        <span>Скопировано!</span>
                    `;
                    
                    setTimeout(() => {
                        button.classList.remove('copied');
                        button.innerHTML = originalHtml;
                    }, 2000);
                }
            })
            .catch(err => {
                console.error('Failed to copy table:', err);
                fallbackCopyTextToClipboard(tableText);
            });
    } else {
        fallbackCopyTextToClipboard(tableText);
    }
}

// Copy message to clipboard
function copyMessageToClipboard(messageId, messageText) {
    // Decode the escaped text
    const decodedText = messageText
        .replace(/\\n/g, '\n')
        .replace(/\\'/g, "'")
        .replace(/&amp;/g, "&")
        .replace(/&lt;/g, "<")
        .replace(/&gt;/g, ">")
        .replace(/&quot;/g, '"')
        .replace(/&#039;/g, "'");
    
    // Use modern clipboard API if available
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(decodedText)
            .then(() => {
                // Show success feedback
                const copyBtn = document.querySelector(`[onclick*="copyMessageToClipboard('${messageId}'"]`);
                if (copyBtn) {
                    const originalIcon = copyBtn.innerHTML;
                    copyBtn.innerHTML = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <polyline points="20 6 9 17 4 12"></polyline>
                    </svg>`;
                    copyBtn.style.color = '#10b981';
                    
                    setTimeout(() => {
                        copyBtn.innerHTML = originalIcon;
                        copyBtn.style.color = '';
                    }, 2000);
                }
            })
            .catch(err => {
                console.error('Failed to copy text: ', err);
                fallbackCopyTextToClipboard(decodedText);
            });
    } else {
        // Fallback for older browsers
        fallbackCopyTextToClipboard(decodedText);
    }
}

// Fallback copy function for older browsers
function fallbackCopyTextToClipboard(text) {
    const textArea = document.createElement("textarea");
    textArea.value = text;
    textArea.style.position = "fixed";
    textArea.style.top = "-9999px";
    document.body.appendChild(textArea);
    textArea.focus();
    textArea.select();

    try {
        const successful = document.execCommand('copy');
        if (successful) {
            console.log('Fallback: Text copied to clipboard');
        } else {
            console.error('Fallback: Failed to copy');
        }
    } catch (err) {
        console.error('Fallback: Unable to copy', err);
    }

    document.body.removeChild(textArea);
}

function sendFeedback(messageId, rating) {
    const comment = rating === 'bad' ? document.getElementById(`comment-${messageId}`).value : '';
    const csrfToken = getCsrfTokenCommon();

    fetch('/chat/save_users_feedback/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken
        },
        body: JSON.stringify({
            message_id: messageId,
            rating: rating,
            comment: comment
        })
    })
    .then(response => response.json())
    .then(data => {
        console.log(data);
        if (data.status === 'success') {
            alert('Отзыв успешно отправлен');
            // Скрыть форму комментария после отправки
            if (rating === 'bad') {
                document.getElementById(`comment-form-${messageId}`).style.display = 'none';
            }
        } else {
            alert('Произошла ошибка при отправке отзыва.');
        }
    })
    .catch(error => {
        console.error('Ошибка:', error);
        alert('Произошла ошибка при отправке отзыва.');
    });

}

// ====== УПРАВЛЕНИЕ ЧАТАМИ (переименование и удаление) ======

let currentConversationMenuId = null;

// Функция для получения cookie по имени
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// Показать контекстное меню для чата
function showConversationMenu(event, conversationId, isFavorite) {
    event.stopPropagation();
    
    const menu = document.getElementById('conversationContextMenu');
    currentConversationMenuId = conversationId;
    
    // Обновляем текст пункта меню в зависимости от статуса избранного
    const favoriteMenuItem = document.getElementById('toggleFavoriteMenuItem');
    if (favoriteMenuItem) {
        const actionText = isFavorite ? 'Убрать из избранного' : 'Добавить в избранное';
        favoriteMenuItem.innerHTML = `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <span>${actionText}</span>
        `;
        favoriteMenuItem.setAttribute('data-is-favorite', isFavorite);
    }
    
    // Позиционируем меню
    menu.style.left = event.pageX + 'px';
    menu.style.top = event.pageY + 'px';
    menu.classList.add('visible');
    
    // Закрываем меню при клике вне его
    setTimeout(() => {
        document.addEventListener('click', hideConversationMenu);
    }, 100);
}

// Скрыть контекстное меню
function hideConversationMenu() {
    const menu = document.getElementById('conversationContextMenu');
    menu.classList.remove('visible');
    document.removeEventListener('click', hideConversationMenu);
}

// Переименовать чат
async function renameConversation() {
    if (!currentConversationMenuId) return;
    
    const conversationItem = document.querySelector(`.conversation-item[data-id="${currentConversationMenuId}"]`);
    const titleElement = conversationItem?.querySelector('.conversation-title');
    const currentTitle = titleElement?.textContent || '';
    
    const newTitle = prompt('Введите новое название чата:', currentTitle);
    if (!newTitle || newTitle === currentTitle) {
        hideConversationMenu();
        return;
    }
    
    try {
        const response = await fetch(`/chat/rename_conversation/${currentConversationMenuId}/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({ title: newTitle })
        });
        
        const data = await response.json();
        
        if (data.success) {
            // Обновляем название в интерфейсе
            if (titleElement) {
                titleElement.textContent = data.title;
            }
        } else {
            alert(data.error || 'Не удалось переименовать чат');
        }
    } catch (error) {
        console.error('Ошибка при переименовании чата:', error);
        alert('Произошла ошибка при переименовании чата');
    }
    
    hideConversationMenu();
}

// Удалить чат
async function deleteConversation() {
    if (!currentConversationMenuId) return;
    
    if (!confirm('Вы уверены, что хотите удалить этот чат?')) {
        hideConversationMenu();
        return;
    }
    
    try {
        const response = await fetch(`/chat/delete_conversation/${currentConversationMenuId}/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({})
        });
        
        const data = await response.json();
        
        if (data.success) {
            // Удаляем чат из интерфейса
            const conversationItem = document.querySelector(`.conversation-item[data-id="${currentConversationMenuId}"]`);
            if (conversationItem) {
                conversationItem.remove();
            }
            
            // Если удаленный чат был активным, сбрасываем выбор
            if (currentConversationId === currentConversationMenuId) {
                currentConversationId = null;
                document.getElementById('chat').innerHTML = '';
            }
        } else {
            alert(data.error || 'Не удалось удалить чат');
        }
    } catch (error) {
        console.error('Ошибка при удалении чата:', error);
        alert('Произошла ошибка при удалении чата');
    }
    
    hideConversationMenu();
}

// Переключить статус избранного для чата
async function toggleFavorite() {
    if (!currentConversationMenuId) return;
    
    try {
        const response = await fetch(`/chat/toggle_favorite/${currentConversationMenuId}/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            }
        });
        
        const data = await response.json();
        
        if (data.success) {
            // Перезагружаем список чатов для обновления разделов
            location.reload();
        } else {
            alert(data.error || 'Не удалось обновить статус избранного');
        }
    } catch (error) {
        console.error('Ошибка при обновлении статуса избранного:', error);
        alert('Произошла ошибка при обновлении статуса избранного');
    }
    
    hideConversationMenu();
}

// Функция для переключения состояния боковой панели
function toggleSidebar() {
    const panel = document.getElementById('conversations-panel');
    const collapsedPanel = document.getElementById('conversations-panel-collapsed');
    const body = document.body;
    
    sidebarCollapsed = !sidebarCollapsed;
    
    if (sidebarCollapsed) {
        // Сворачиваем панель
        panel.classList.add('collapsed');
        collapsedPanel.style.display = 'flex';
        body.classList.add('sidebar-collapsed');
    } else {
        // Разворачиваем панель
        panel.classList.remove('collapsed');
        collapsedPanel.style.display = 'none';
        body.classList.remove('sidebar-collapsed');
    }
    
    // Сохраняем состояние в localStorage
    localStorage.setItem('sidebarCollapsed', sidebarCollapsed);
}

// Инициализация состояния панели при загрузке страницы
document.addEventListener('DOMContentLoaded', function() {
    // Восстанавливаем состояние панели
    if (sidebarCollapsed) {
        const panel = document.getElementById('conversations-panel');
        const collapsedPanel = document.getElementById('conversations-panel-collapsed');
        const body = document.body;
        
        if (panel && collapsedPanel) {
            panel.classList.add('collapsed');
            collapsedPanel.style.display = 'flex';
            body.classList.add('sidebar-collapsed');
        }
    }
});