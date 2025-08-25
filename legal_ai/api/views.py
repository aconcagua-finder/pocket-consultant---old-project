from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError

from legal_ai.api.serializers import PromoCodeSerializer
from legal_ai.payments.services.tariff_service import TariffService
from legal_ai.settings import LOGGER


class PromoCodeView(APIView):
    """
    API эндпоинт для применения промокодов
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = PromoCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        promo_code = serializer.validated_data['promo_code']
        
        user = request.user
        
        try:
            self._apply_promo_code(user, promo_code)
        except ValidationError as e:
            return Response(
                {"data": None, "error": str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            LOGGER.error(f"Promo code error: {str(e)}", exc_info=True)
            return Response(
                {"data": None, "error": "Failed to apply promo code"}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        # Обновляем данные пользователя
        user.refresh_from_db()
        
        user_data = {
            "tariff_name": user.tariff.name if user.tariff else None,
            "tariff_query_limit": user.tariff.query_limit if user.tariff else 0,
            "tariff_start_date": user.tariff_start_date,
            "tariff_expiration_date": user.tariff_expiration_date,
            "referrer_query_quantity": user.referrer_query_quantity,
            "base_query_quantity": user.base_query_quantity,
            "promo_code": user.promo_code,
            "user_email": user.email
        }
        
        return Response({
            "data": {
                "message": "Промокод успешно применен",
                "user_data": user_data
            },
            "error": None
        })
    
    def _apply_promo_code(self, user, promo_code):
        PREMIUM_PROMO_CODES = {'CFU', 'CFUNALOG', 'CFUGROUP', 'CFUPROMO'}
        
        if promo_code not in PREMIUM_PROMO_CODES:
            raise ValidationError("Недействительный промокод")
        
        if user.promo_code in PREMIUM_PROMO_CODES:
            raise ValidationError("Вы уже активировали промокод для премиум-подписки")
        
        TariffService.set_tariff(user, "Promo", 365)
        user.promo_code = promo_code
        user.save()
        LOGGER.info(f"Промокод {promo_code} успешно применен для пользователя {user.email}")