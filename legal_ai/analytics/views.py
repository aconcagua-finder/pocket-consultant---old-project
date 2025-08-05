from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from legal_ai.chat.models import Conversation, Message
from legal_ai.analytics.services.analytics_service import AnalyticsService


@login_required
def dashboard(request):
    # Существующие метрики
    user_stats = AnalyticsService.get_user_stats()
    conversation_stats = AnalyticsService.get_conversation_stats()
    message_stats = AnalyticsService.get_message_stats()
    daily_users = AnalyticsService.get_daily_active_users()
    returning_users = AnalyticsService.get_returning_users_stats(max_days=30, step_days=1)
    promo_stats = AnalyticsService.get_promo_code_stats()
    referral_stats = AnalyticsService.get_referral_stats()
    conversation_per_user_stats = AnalyticsService.get_conversations_per_user_stats()

    # Новые данные: последние диалоги
    recent_conversations = (
        Conversation.objects.select_related('user')
        .prefetch_related('messages')
        .order_by('-created_at')[:50]
    )

    context = {
        'user_stats': user_stats,
        'conversation_stats': conversation_stats,
        'message_stats': message_stats,
        'daily_users': daily_users,
        'recent_conversations': recent_conversations,
        'returning_users_minutes': returning_users['minutes'],
        'returning_users_hours': returning_users['hours'],
        'returning_users_days': returning_users['days'],
        'promo_stats': promo_stats,
        'referral_stats': referral_stats,
        'conversation_per_user_stats': conversation_per_user_stats,
    }

    return render(request, 'analytics/dashboard.html', context)


def view_conversation(request, conversation_id):
    conversation = get_object_or_404(
        Conversation.objects.select_related('user').prefetch_related('messages'),
        id=conversation_id
    )
    return render(request, 'analytics/conversation_detail.html', {'conversation': conversation})