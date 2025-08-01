from datetime import datetime
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError
from django.conf import settings
from legal_ai.api.schemas.users import UserProfileSchema, FeedbackCreateSchema
from legal_ai.users.models import Feedback
import logging

logger = logging.getLogger(__name__)


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            user = request.user
            context = self._prepare_profile_data(user)
            validated_data = UserProfileSchema(**context)

            return Response({
                'data': validated_data.__dict__,
                'error': None
            })

        except Exception as e:
            logger.error(f"Profile error: {str(e)}", exc_info=True)
            return Response({
                'data': None,
                'error': 'Failed to load profile data'
            }, status=500)

    def _prepare_profile_data(self, user):
        user_tariff = user.tariff if hasattr(user, 'tariff') else None
        tariff_query_limit = user_tariff.query_limit
        tariff_start_date = user.tariff_start_date
        tariff_expiration_date = user.tariff_expiration_date
        referrer_query_quantity = user.referrer_query_quantity
        auto_subscription = user.save_payment_method
        promo_code = user.promo_code
        referral_link = user.referral_link

        return {
            'tariff_name': user_tariff.name,
            'tariff_query_limit': tariff_query_limit,
            'tariff_start_date': tariff_start_date,
            'tariff_expiration_date': tariff_expiration_date,
            'referrer_query_quantity': referrer_query_quantity,
            'base_query_quantity': user.base_query_quantity,
            'auto_subscription': auto_subscription,
            'promo_code': promo_code,
            'referral_link': referral_link,
            'user_email': user.email
            }




class FeedbackView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            feedback_data = self._validate_feedback_data(request.data)
            self._create_feedback(request.user, feedback_data)

            return Response({
                'data': {
                    'message': 'Feedback submitted successfully'
                },
                'error': None
            }, status=status.HTTP_201_CREATED)

        except ValidationError as e:
            return Response({
                'data': None,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            logger.error(f"Feedback submission failed: {str(e)}", exc_info=True)
            return Response({
                'data': None,
                'error': 'Failed to submit feedback'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _validate_feedback_data(self, data):
        try:
            # Валидация через датакласс
            validated = FeedbackCreateSchema(**data)
            return validated.__dict__
        except TypeError as e:
            raise ValidationError(f"Invalid feedback data: {str(e)}")

    def _create_feedback(self, user, validated_data):
        try:
            return Feedback.objects.create(user=user, feedback_text=validated_data.get('comment', ''))
        except Exception as e:
            logger.error(f"Feedback creation error: {str(e)}")
            raise
