
from legal_ai.api.serializers.users import UserProfileSerializer, FeedbackSerializer
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework import status, serializers
from drf_spectacular.utils import extend_schema_view, extend_schema, OpenApiResponse, OpenApiExample
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError
from legal_ai.settings import LOGGER
from legal_ai.api.schemas.users import  FeedbackCreateSchema
from legal_ai.users.models import Feedback



@extend_schema_view(
    get=extend_schema(
        summary="Получить профиль пользователя",
        description="Возвращает информацию о тарифе пользователя, количестве запросов, промо-коде и email.",
        responses={
            200: UserProfileSerializer,
            500: OpenApiResponse(
                description="Ошибка сервера",
                examples=[
                    OpenApiExample(
                        "Пример ошибки",
                        value={
                            "data": None,
                            "error": "Failed to load profile data"
                        }
                    )
                ]
            )
        },
    )
)
class UserProfileView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserProfileSerializer  # <--- теперь Spectacular видит сериализатор

    def get(self, request):
        try:
            user = request.user
            LOGGER.debug(request)
            LOGGER.debug(request.user)
            if not user.is_authenticated:
                LOGGER.error(f"Profile error: {str(e)}", exc_info=True)
                return Response({
                    'data': None,
                    'error': 'User not autorized'
                }, status=status.HTTP_403_FORBIDDEN)
            context = self._prepare_profile_data(user)
            serializer = self.get_serializer(context)  # GenericAPIView использует serializer_class

            return Response({
                'data': serializer.data,
                'error': None
            }, status=status.HTTP_200_OK)

        except Exception as e:
            LOGGER.error(f"Profile error: {str(e)}", exc_info=True)
            return Response({
                'data': None,
                'error': 'Failed to load profile data'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _prepare_profile_data(self, user):
        user_tariff = user.tariff if hasattr(user, 'tariff') else None
        return {
            'tariff_name': user_tariff.name if user_tariff else "",
            'tariff_query_limit': user_tariff.query_limit if user_tariff else 0,
            'tariff_start_date': user.tariff_start_date,
            'tariff_expiration_date': user.tariff_expiration_date,
            'referrer_query_quantity': user.referrer_query_quantity,
            'base_query_quantity': user.base_query_quantity,
            'auto_subscription': user.save_payment_method,
            'promo_code': user.promo_code or "",
            'referral_link': user.referral_link or "",
            'user_email': user.email
        }


@extend_schema_view(
    post=extend_schema(
        summary="Отправить отзыв",
        description="Позволяет пользователю отправить текстовый отзыв.",
        request=FeedbackSerializer,
        responses={
            status.HTTP_201_CREATED: OpenApiResponse(
                description="Отзыв успешно создан",
                examples=[
                    OpenApiExample(
                        "Пример успешного ответа",
                        value={
                            "data": {"message": "Feedback submitted successfully"},
                            "error": None
                        }
                    )
                ]
            ),
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Ошибка валидации данных",
                examples=[
                    OpenApiExample(
                        "Пример ошибки валидации",
                        value={
                            "data": None,
                            "error": "Invalid feedback data: comment is required"
                        }
                    )
                ]
            ),
            status.HTTP_500_INTERNAL_SERVER_ERROR: OpenApiResponse(
                description="Ошибка сервера",
                examples=[
                    OpenApiExample(
                        "Пример ошибки сервера",
                        value={
                            "data": None,
                            "error": "Failed to submit feedback"
                        }
                    )
                ]
            ),
        },
    )
)
class FeedbackView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = FeedbackSerializer

    def post(self, request):
        LOGGER.debug(request.headers)
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            self._create_feedback(request.user, serializer.validated_data)

            return Response({
                'data': {"message": "Feedback submitted successfully"},
                'error': None
            }, status=status.HTTP_201_CREATED)

        except ValidationError as e:
            return Response({
                'data': None,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            LOGGER.error(f"Feedback submission failed: {str(e)}", exc_info=True)
            return Response({
                'data': None,
                'error': 'Failed to submit feedback'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _create_feedback(self, user, validated_data):
        try:
            return Feedback.objects.create(user=user, feedback_text=validated_data.get('comment', ''))
        except Exception as e:
            LOGGER.error(f"Feedback creation error: {str(e)}")
            raise