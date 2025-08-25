from django.urls import path
from rest_framework_simplejwt.views import (
    TokenRefreshView,
    TokenVerifyView
)
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView
)
from legal_ai.api.views.auth import HybridLoginView
from legal_ai.api.views.chat import (
    ConversationListView,
    ConversationDetailView,
    MessageGenerateView,
    MessageRateView
)
from legal_ai.api.views.users import UserProfileView, FeedbackView
from legal_ai.api.views.payments import (
    PromoCodeView,
    PaymentCheckoutView,
    SubscriptionView
)

app_name = 'api'

urlpatterns = [
    # API Documentation
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='api:schema'), name='swagger-ui'),
    path('redoc/', SpectacularRedocView.as_view(url_name='api:schema'), name='redoc'),
    
    # Аутентификация
    path('v2/auth/login/', HybridLoginView.as_view(), name='api-login'),
    path('v2/auth/token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('v2/auth/token/verify/', TokenVerifyView.as_view(), name='token-verify'),

    # Users
    path('v2/users/me/', UserProfileView.as_view(), name='user-profile'),
    path('v2/users/feedback/', FeedbackView.as_view(), name='user-feedback'),

    # Chat
    path('v2/chat/conversations/', ConversationListView.as_view(), name='chat-list'),
    path('v2/chat/conversations/<int:id>/', ConversationDetailView.as_view(), name='chat-detail'),
    path('v2/chat/generate/', MessageGenerateView.as_view(), name='message-generate'),
    path('v2/chat/messages/<int:id>/rate/', MessageRateView.as_view(), name='message-rate'),

    # Payments
    path('v2/payment/promo/', PromoCodeView.as_view(), name='apply-promo'),
    path('v2/payment/checkout/', PaymentCheckoutView.as_view(), name='payment-checkout'),
    path('v2/subscription/', SubscriptionView.as_view(), name='subscription-info'),
    
    # Existing promo-code endpoint (for backwards compatibility)
    path('promo-code/', PromoCodeView.as_view(), name='promo-code'),
]