from django.db.models import OuterRef, Subquery
from rest_framework.views import APIView
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError
from legal_ai.api.schemas.chat import ConversationCreateSchema,MessageGenerateSchema,MessageRateSchema
from legal_ai.chat.models import Conversation, Message, Citation, Feedback
from django.shortcuts import get_object_or_404
from legal_ai.settings import LOGGER
from legal_ai.api.serializers.chat import ConversationDetailSerializer
from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    OpenApiParameter,
    OpenApiExample,
    OpenApiResponse
)


@extend_schema_view(
    get=extend_schema(
        summary="Список диалогов",
        description="Возвращает список всех диалогов пользователя с краткой информацией",
        parameters=[
            OpenApiParameter(
                name="limit",
                type=int,
                location=OpenApiParameter.QUERY,
                description="Лимит диалогов (по умолчанию 20)",
                required=False,
            ),
            OpenApiParameter(
                name="offset",
                type=int,
                location=OpenApiParameter.QUERY,
                description="Смещение (для пагинации)",
                required=False,
                examples=0
            )
        ],
        responses={
            200: OpenApiResponse(
                description="Успешный ответ",
                examples=[
                    OpenApiExample(
                        "Пример ответа",
                        value={
                            "data": [
                                {
                                    "id": 1,
                                    "preview": "Привет! Как мне помочь?",
                                    "updated_at": "2023-10-20T14:30:00Z",
                                    "message_count": 5
                                }
                            ],
                            "error": None
                        }
                    )
                ]
            )
        },
        tags=["Chat"]
    )
)
class ConversationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            conversations = Conversation.objects.filter(
                user=request.user
            ).prefetch_related('messages').order_by('-updated_at')

            return Response({
                'data': [{
                    'id': conv.id,
                    'preview': conv.messages.first().content[:50] if conv.messages.exists() else '',
                    'updated_at': conv.updated_at.isoformat(),
                    'message_count': conv.messages.count()
                } for conv in conversations],
                'error': None
            })

        except Exception as e:
            LOGGER.error(f"Conversation list error: {str(e)}")
            return Response({
                'data': None,
                'error': 'Failed to load conversations'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@extend_schema_view(
    get=extend_schema(
        operation_id="chat_conversation_detail",
        summary="Получить детали диалога",
        description="Возвращает сообщения из диалога с последней оценкой и комментарием",
        responses={200: ConversationDetailSerializer}
    ),
    delete=extend_schema(
        operation_id="chat_conversation_delete",
        summary="Удалить диалог",
        description="Удаляет выбранный диалог пользователя",
        responses={200: OpenApiResponse(description="Диалог успешно удалён")}
    )
)
class ConversationDetailView(RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ConversationDetailSerializer

    def get(self, request, id):

        try:
            id = id
            latest_feedback = Feedback.objects.filter(
                message=OuterRef('pk')
            ).order_by('-created_at')

            conv = get_object_or_404(Conversation, id=id, user=request.user)

            messages = conv.messages.annotate(
                latest_rating=Subquery(latest_feedback.values('rating')[:1]),
                latest_comment=Subquery(latest_feedback.values('comment')[:1])
            ).order_by('created_at')

            data = {
                    'id': conv.id,
                    'messages': [{
                        'id': msg.id,
                        'content': msg.content,
                        'is_user': msg.is_user,
                        'created_at': msg.created_at.isoformat(),
                        'citations': [c.content for c in msg.citations.all()],
                        'latest_rating': msg.latest_rating,
                        'comment': msg.latest_comment,
                    } for msg in messages]
                }
            LOGGER.debug(data)
            return Response({
                'data': data,
                'error': None
            })

        except Exception as e:
            LOGGER.error(f"Conversation detail error: {str(e)}")
            return Response({
                'data': None,
                'error': 'Failed to load conversation'
            }, status=500)

    def delete(self, request, id):
        try:
            conv = get_object_or_404(Conversation, pk=id, user=request.user)
            conv.delete()

            return Response({
                'data': {'message': 'Conversation deleted'},
                'error': None
            }, status=status.HTTP_200_OK)

        except Exception as e:
            LOGGER.error(f"Conversation delete error: {str(e)}")
            return Response({
                'data': None,
                'error': 'Failed to delete conversation'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class MessageGenerateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            data = MessageGenerateSchema(**request.data)
            conv = self._get_conversation(request.user, data.conversation_id)

            # Ваша логика генерации ответа
            ai_message = self._generate_ai_response(conv, data.message_content)

            return Response({
                'data': {
                    'id': ai_message.pk,
                    'content': ai_message.content,
                    'conversation_id': conv.id,
                    'citations': list(ai_message.citations.values_list('content', flat=True))
                },
                'error': None
            })

        except ValidationError as e:
            return Response({
                'data': None,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            LOGGER.error(f"Message generation error: {str(e)}")
            return Response({
                'data': None,
                'error': 'Failed to generate response'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _get_conversation(self, user, conv_id=None):
        if conv_id:
            return get_object_or_404(Conversation, pk=conv_id, user=user)
        return Conversation.objects.create(user=user)

    def _generate_ai_response(self, conversation, user_message):
        # Ваш код генерации ответа AI
        pass


class MessageRateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        try:
            data = MessageRateSchema(**request.data)
            message = get_object_or_404(Message, pk=id, conversation__user=request.user)

            # Обновляем оценку сообщения
            message.rating = data.rating
            message.save()

            return Response({
                'data': {'message': 'Rating saved'},
                'error': None
            }, status=status.HTTP_200_OK)

        except ValidationError as e:
            return Response({
                'data': None,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            LOGGER.error(f"Message rating error: {str(e)}")
            return Response({
                'data': None,
                'error': 'Failed to save rating'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)