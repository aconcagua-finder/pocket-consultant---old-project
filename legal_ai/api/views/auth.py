from rest_framework.views import APIView
from rest_framework.response import Response
from django.contrib.auth import login
from rest_framework_simplejwt.tokens import RefreshToken
from django.http import HttpResponseRedirect
from django.conf import settings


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