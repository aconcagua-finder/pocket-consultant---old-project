from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from legal_ai.chat.models import Conversation, Message, Citation, Feedback
from legal_ai.users.models import User
from legal_ai.settings import LOGGER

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


from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


User = get_user_model()


class LogoutViewTest(APITestCase):
    def setUp(self):
        # Создаём пользователя
        self.user = User.objects.create_user(username="testuser", password="testpass")

        # Обычный Django логин (ставит сессию)
        self.client.login(username="testuser", password="testpass")

        # Генерация JWT и установка в куки
        token = RefreshToken.for_user(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token.access_token}")
        self.client.cookies['access_token'] = str(token.access_token)
        self.client.cookies['refresh_token'] = str(token)
        self.url = reverse("api-logout")

    def test_logout(self):
        # Проверяем, что пользователь аутентифицирован
        response_before = self.client.get("/")
        LOGGER.debug(response_before.status_code)
        self.assertTrue(response_before.wsgi_request.user.is_authenticated)

        # Отправляем POST на logout
        response = self.client.get(self.url)
        LOGGER.debug(response.content)
        LOGGER.debug(response.status_code)
        # Проверяем статус
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем тело ответа
        self.assertEqual(response.data["detail"], "Successfully logged out")
        self.assertEqual(response.data["redirect_url"], "/users/login")

        # Проверяем, что куки удалены
        self.assertNotIn("access_token", response.cookies)
        self.assertNotIn("refresh_token", response.cookies)

        # Проверяем, что пользователь больше не аутентифицирован
        response_after = self.client.get("/")
        self.assertFalse(response_after.wsgi_request.user.is_authenticated)


class UserProfileViewJWTTest(APITestCase):
    def setUp(self):
        # Создаём пользователя
        self.user = User.objects.create_user(
            username="testuser",
            password="testpass",
            email="testuser@example.com"
        )

        # Генерируем JWT
        refresh = RefreshToken.for_user(self.user)
        self.access_token = str(refresh.access_token)

        # URL для теста (убедись, что name="user-profile" в urls.py)
        self.url = reverse("user-profile")

    def test_get_profile_with_valid_jwt(self):
        """Успешный доступ по валидному JWT"""
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.json())
        self.assertIsNone(response.json()["error"])
        self.assertEqual(response.json()["data"]["user_email"], "testuser@example.com")

    def test_get_profile_without_jwt(self):
        """Запрос без токена — должен вернуть 401"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_profile_with_invalid_jwt(self):
        """Запрос с неверным токеном — должен вернуть 401"""
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalidtoken")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
