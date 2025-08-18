# from django.urls import path
# from rest_framework_simplejwt.views import (
#     TokenRefreshView,
#     TokenVerifyView
# )
# from legal_ai.api.views.auth import (
#     login_view,
# )
#
# urlpatterns = [
#     # Аутентификация (JWT + Django Session)
#     path('v2/auth/login/', login_view.HybridLoginView.as_view(), name='api-login'),
#     # path('v2/auth/logout/', auth_views.HybridLogoutView.as_view(), name='api-logout'),
#     # path('v2/auth/token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
#     # path('v2/auth/token/verify/', TokenVerifyView.as_view(), name='token-verify'),
#     #
#     # # Пользовательские данные
#     # path('v2/users/me/', user_views.UserProfileView.as_view(), name='user-profile'),
#     # path('v2/users/feedback/', user_views.FeedbackView.as_view(), name='user-feedback'),
#     #
#     # # Чат
#     # path('v2/chat/conversations/', chat_views.ConversationListView.as_view(), name='chat-list'),
#     # path('v2/chat/conversations/<int:pk>/', chat_views.ConversationDetailView.as_view(), name='chat-detail'),
#     # path('v2/chat/generate/', chat_views.MessageGenerateView.as_view(), name='message-generate'),
#     # path('v2/chat/messages/<int:pk>/rate/', chat_views.MessageRateView.as_view(), name='message-rate'),
#     #
#     # # Платежи и тарифы
#     # path('v2/payment/promo/', payment_views.PromoCodeView.as_view(), name='apply-promo'),
#     # path('v2/payment/checkout/', payment_views.PaymentCheckoutView.as_view(), name='payment-checkout'),
#     # path('v2/subscription/', payment_views.SubscriptionView.as_view(), name='subscription-info'),
#     #
#     # # Системные
#     # path('v2/system/health/', auth_views.HealthCheckView.as_view(), name='health-check'),
# ]


from django.urls import path
from rest_framework_simplejwt.views import (
    TokenRefreshView,
    TokenVerifyView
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


urlpatterns = [
    # Аутентификация
    #path('v2/auth/login/', HybridLoginView.as_view(), name='api-login'),
    #path('v2/auth/logout/', HybridLogoutView.as_view(), name='api-logout'),
    path('v2/auth/token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('v2/auth/token/verify/', TokenVerifyView.as_view(), name='token-verify'),

    # users
    path('v2/users/me/', UserProfileView.as_view(), name='user-profile'),
    path('v2/users/feedback/', FeedbackView.as_view(), name='user-feedback'),

    # chat
    path('v2/chat/conversations/', ConversationListView.as_view(), name='chat-list'),
    path('v2/chat/conversations/<int:id>/', ConversationDetailView.as_view(), name='chat-detail'),
    path('v2/chat/generate/', MessageGenerateView.as_view(), name='message-generate'),
    path('v2/chat/messages/<int:id>/rate/', MessageRateView.as_view(), name='message-rate'),

    # payments
    path('v2/payment/promo/', PromoCodeView.as_view(), name='apply-promo'),
    path('v2/payment/checkout/', PaymentCheckoutView.as_view(), name='payment-checkout'),
    # path('v2/subscription/', SubscriptionView.as_view(), name='subscription-info'),
]
