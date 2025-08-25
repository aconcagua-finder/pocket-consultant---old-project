from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('legal_ai.core.urls')),
    path('users/', include(('legal_ai.users.urls', 'users'), namespace='users')),
    path('chat/', include(('legal_ai.chat.urls', 'chat'), namespace='chat')),
    path('feedback/', include('legal_ai.feedback.urls')),
    path('payments/', include('legal_ai.payments.urls')),
    path('api/', include('legal_ai.api.urls')),
    path('analytics/', include('legal_ai.analytics.urls')),  # Добавляем URL для аналитики
] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
