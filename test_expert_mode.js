// Тестирование экспертного режима через API
// Вставьте этот код в консоль браузера после входа в систему

async function testExpertMode() {
    console.log('=== Тестирование экспертного режима ===');
    
    // 1. Создаем новый экспертный диалог
    console.log('1. Создаем экспертный диалог...');
    const createResponse = await fetch('/chat/create_conversation/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            is_expert: true
        })
    });
    
    const createData = await createResponse.json();
    console.log('Создан диалог:', createData);
    const chatId = createData.chat_id;
    
    // 2. Отправляем первое сообщение (должны получить уточняющие вопросы)
    console.log('\n2. Отправляем первое сообщение в экспертном режиме...');
    const firstMessage = await fetch('/chat/send_message/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            messages: [{role: 'user', content: 'Хочу открыть ИП для IT деятельности'}],
            is_expert: true,
            conversation_id: chatId,
            settings: {max_tokens: 4096, temperature: 0.7}
        })
    });
    
    const firstResponse = await firstMessage.json();
    console.log('Первый ответ (уточняющие вопросы):');
    console.log(firstResponse.assistant_message);
    
    // 3. Ждем 3 секунды
    await new Promise(resolve => setTimeout(resolve, 3000));
    
    // 4. Отправляем второе сообщение с уточнениями
    console.log('\n3. Отправляем ответы на уточняющие вопросы...');
    const secondMessage = await fetch('/chat/send_message/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            messages: [
                {role: 'user', content: 'Хочу открыть ИП для IT деятельности'},
                {role: 'assistant', content: firstResponse.assistant_message},
                {role: 'user', content: 'Я в Москве, буду разрабатывать мобильные приложения, планирую работать с российскими клиентами, опыта предпринимательства нет'}
            ],
            is_expert: true,
            conversation_id: chatId,
            settings: {max_tokens: 4096, temperature: 0.7}
        })
    });
    
    const secondResponse = await secondMessage.json();
    console.log('Второй ответ (экспертный анализ через GPT-5):');
    console.log(secondResponse.assistant_message);
    console.log('Цитаты:', secondResponse.citations);
    
    // 5. Проверяем логи режима
    console.log('\n=== Проверьте Docker логи для деталей обработки ===');
    console.log('Ищите строки с "Режим обработки:" и "ЭКСПЕРТНЫЙ режим"');
    
    return {
        chatId,
        firstResponse: firstResponse.assistant_message,
        secondResponse: secondResponse.assistant_message
    };
}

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

// Запуск теста
testExpertMode().then(result => {
    console.log('\n=== Тест завершен ===');
    console.log('ID диалога:', result.chatId);
}).catch(error => {
    console.error('Ошибка при тестировании:', error);
});