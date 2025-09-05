from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from django.contrib.auth import logout
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework import status
from django.http import HttpResponseRedirect
from django.conf import settings
from rest_framework.permissions import IsAuthenticated
from legal_ai.api.serializers.auth import LogoutResponseSerializer


class HybridLoginView(APIView):
    def post(self, request):
        # Здесь ваша логика аутентизации
        if request.user.is_authenticated:
            # Генерация JWT
            refresh = RefreshToken.for_user(request.user)

            response_data = {
                'access_token': str(refresh.access_token),
                'refresh_token': str(refresh),
                'user_id': request.user.id
            }

            # Для AJAX запросов
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return Response(response_data)

            # Для обычных форм
            response = HttpResponseRedirect('/chat/')
            response.set_cookie(
                'access_token',
                response_data['access_token'],
                httponly=True,
                secure=not settings.DEBUG,
                samesite='Lax'
            )
            return response

        return Response({'error': 'Not authenticated'}, status=401)


    # @extend_schema(
    #     summary="Обновление access токена по refresh токену из cookie",
    #     description="""
    #     Этот эндпоинт принимает refresh токен из httpOnly cookie и возвращает новый access токен.
    #     Тело запроса не требуется.
    #     """,
    #     request=None,  # Потому что тело не передаем
    #     responses={
    #         200: OpenApiResponse(
    #             description="Успешное обновление токена",
    #             response=TokenRefreshSerializer  # Используем стандартный сериализатор из simplejwt
    #         ),
    #         400: OpenApiResponse(description="Refresh token не найден или неверен"),
    #     },
    #     methods=['POST']
    # )
    # class CookieTokenRefreshView(TokenRefreshView):
    #     def post(self, request, *args, **kwargs):
    #         refresh_token = request.COOKIES.get('refresh_token')
    #
    #         if not refresh_token:
    #             return Response({"detail": "Refresh token not found in cookies."}, status=status.HTTP_400_BAD_REQUEST)
    #
    #         request.data._mutable = True
    #         request.data['refresh'] = refresh_token
    #         request.data._mutable = False
    #
    #         response = super().post(request, *args, **kwargs)
    #
    #         if response.status_code == 200 and 'access' in response.data:
    #             access_token = response.data['access']
    #             response.set_cookie(
    #                 'access_token',
    #                 access_token,
    #                 httponly=True,
    #                 secure=not settings.DEBUG,
    #                 samesite='Lax',
    #                 max_age=3600
    #             )
    #         return response


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = LogoutResponseSerializer

    @extend_schema(
        operation_id="logout",
        description="Logout user and clear authentication cookies.",
        responses={
            200: OpenApiResponse(
                response={
                    "type": "object",
                    "properties": {
                        "detail": {"type": "string", "example": "Successfully logged out"},
                        "redirect_url": {"type": "string", "example": "/users/login"},
                    },
                },
                description="Successfully logged out"
            ),
            401: OpenApiResponse(description="Unauthorized"),
        },
    )
    def post(self, request, *args, **kwargs):
        logout(request)
        response = Response(
            {"detail": "Successfully logged out", "redirect_url": "/users/login"},
            status=status.HTTP_200_OK
        )
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")
        return response
