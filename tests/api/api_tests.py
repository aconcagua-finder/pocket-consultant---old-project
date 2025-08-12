from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from legal_ai.chat.models import Conversation, Message, Citation, Feedback

User = get_user_model()

class ConversationDetailViewTest(APITestCase):
    def setUp(self):
        # Создаём пользователя
        self.user = User.objects.create_user(username='testuser', password='testpass')

        # Логинимся
        self.client.login(username='testuser', password='testpass')
        self.client.force_authenticate(user=self.user)  # <— авторизация
        # Создаём тестовый разговор
        self.conversation = Conversation.objects.create(user=self.user)

        # Создаём сообщение
        self.message = Message.objects.create(
            conversation=self.conversation,
            content="Hello world",
            is_user=True
        )

        Feedback.objects.create(
            message=self.message,
            rating='bad',
            comment='Не понравилось'
        )



        # Добавляем цитату
        citation = Citation.objects.create(content="Test citation")
        self.message.citations.add(citation)

    def test_get_conversation_detail(self):
        url = reverse('chat-detail', kwargs={'id': self.conversation.id})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()['data']

        # Проверяем, что вернулись корректные данные
        self.assertEqual(data['id'], self.conversation.id)
        self.assertEqual(len(data['messages']), 1)
        self.assertEqual(data['messages'][0]['content'], "Hello world")
        self.assertEqual(data['messages'][0]['citations'], ["Test citation"])


class ConversationDeleteTest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')

        # Логинимся
        self.client.login(username='testuser', password='testpass')
        self.client.force_authenticate(user=self.user)  # <— авторизация
        # Создаём тестовый разговор
        self.conversation = Conversation.objects.create(user=self.user)

        # Создаём сообщение
        self.message = Message.objects.create(
            conversation=self.conversation,
            content="Hello world",
            is_user=True
        )

        Feedback.objects.create(
            message=self.message,
            rating='bad',
            comment='Не понравилось'
        )
        self.url = reverse("chat-detail", kwargs={"id": self.conversation.id})
        # Если нужен токен — здесь можно сделать авторизацию
        # self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_delete_conversation(self):
        """Проверка удаления диалога"""
        response = self.client.delete(self.url)

        #self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(
            Conversation.objects.filter(id=self.conversation.id).exists(),
            "Диалог не был удалён из базы"
        )