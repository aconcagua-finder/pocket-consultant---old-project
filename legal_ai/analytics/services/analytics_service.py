from collections import defaultdict, Counter
from django.db.models import Count, Avg
from django.db.models.functions import TruncDay
from legal_ai.chat.models import Conversation, Message
from legal_ai.users.models import User


class AnalyticsService:

    @staticmethod
    def get_user_stats():
        total_users = User.objects.count()
        # Считаем все уникальные пользователи, у которых был хотя бы один диалог
        unique_users = Conversation.objects.values('user').distinct().count()

        # Получаем даты первого диалога для каждого пользователя
        users_by_first_conversation = (
            Conversation.objects
            .annotate(day=TruncDay('created_at'))
            .values('user', 'day')
            .order_by('user', 'created_at')
        )

        day_counts = defaultdict(int)
        seen_users = set()

        for entry in users_by_first_conversation:
            user_id = entry['user']
            if user_id not in seen_users:
                day = entry['day'].strftime('%Y-%m-%d')
                day_counts[day] += 1
                seen_users.add(user_id)

        users_by_day = sorted(day_counts.items())

        return {
            "unique_users": unique_users,
            "users_by_day": users_by_day,
            "total_users": total_users,
        }

    @staticmethod
    def get_conversation_stats():
        total = Conversation.objects.count()
        avg_messages = Message.objects.values('conversation') \
            .annotate(count=Count('id')) \
            .aggregate(avg=Avg('count'))

        return {
            "total_conversations": total,
            "avg_messages_per_conversation": round(avg_messages['avg'] or 0, 2)
        }

    @staticmethod
    def get_message_stats():
        message_types = Message.objects.values_list('is_user', flat=True)
        stats = Counter(message_types)

        return {
            "user_messages": stats.get(True, 0),
            "ai_messages": stats.get(False, 0)
        }

    @staticmethod
    def get_daily_active_users():
        # Получаем уникальные пары (день, пользователь)
        daily_users_raw = (
            Conversation.objects
            .annotate(day=TruncDay('created_at'))  # Обрезаем дату до дня
            .values('day', 'user')  # Группируем по пользователю и дню
            .distinct()  # Уникальные пары (день, пользователь)
        )

        # Теперь агрегируем по дням
        from collections import defaultdict
        daily_users = defaultdict(int)
        for entry in daily_users_raw:
            daily_users[entry['day'].strftime('%Y-%m-%d')] += 1

        # Сортируем по дате
        sorted_daily_users = sorted(daily_users.items())

        return sorted_daily_users


    @staticmethod
    def get_returning_users_stats(max_days=30, step_days=1):
        result_days = defaultdict(int)  # для дней
        result_minutes = defaultdict(int)  # для минут (до 60)
        result_hours = defaultdict(int)  # для часов (до 24)

        for conversation in Conversation.objects.select_related('user').prefetch_related('messages').all():
            messages = conversation.messages.order_by('created_at')

            last_time = None
            for message in messages:
                if last_time:
                    delta = message.created_at - last_time
                    total_seconds = delta.total_seconds()

                    # --- Анализ по минутам (до 60) ---
                    if 0 < total_seconds <= 60 * 5:  # 0 < delta <= 5 минут
                        result_minutes['5'] += 1
                    elif 60 * 5 < total_seconds <= 60 * 15:
                        result_minutes['15'] += 1
                    elif 60 * 15 < total_seconds <= 60 * 30:
                        result_minutes['30'] += 1
                    elif 60 * 30 < total_seconds <= 3600:
                        result_minutes['60'] += 1

                    # --- Анализ по часам (до 24) ---
                    elif 3600 < total_seconds <= 6 * 3600:
                        result_hours['6'] += 1
                    elif 6 * 3600 < total_seconds <= 12 * 3600:
                        result_hours['12'] += 1
                    elif 12 * 3600 < total_seconds <= 24 * 3600:
                        result_hours['24'] += 1

                    # --- Анализ по дням (до max_days) ---
                    elif 24 * 3600 < total_seconds <= max_days * 86400:
                        days = total_seconds // 86400
                        group = (days // step_days) * step_days
                        result_days[group] += 1

                last_time = message.created_at

        # --- Группировка дней ---
        sorted_days = sorted(result_days.items())

        return {
            'minutes': [
                ('До 5 мин', result_minutes['5']),
                ('5–15 мин', result_minutes['15']),
                ('15–30 мин', result_minutes['30']),
                ('30–60 мин', result_minutes['60']),
            ],
            'hours': [
                ('1–6 часов', result_hours['6']),
                ('6–12 часов', result_hours['12']),
                ('12–24 часа', result_hours['24']),
            ],
            'days': sorted_days,
        }

    @staticmethod
    def get_promo_code_stats():
        promo_codes = ['CFU', 'CFUNALOG', 'CFUGROUP', 'CFUPROMO']
        stats = {}

        # Общее число пользователей с каким-либо промокодом
        total_with_promo = User.objects.filter(promo_code__isnull=False).exclude(promo_code='').count()

        # Количество по каждому промокоду
        for code in promo_codes:
            count = User.objects.filter(promo_code=code).count()
            stats[code] = count

        return {
            'total_with_promo': total_with_promo,
            'by_promo_code': stats
        }


    @staticmethod
    def get_referral_stats():
        """
        Статистика по реферальным пользователям
        """
        total_referrals = User.objects.exclude(referrer=None).count()
        users_with_referrer = User.objects.exclude(referrer=None)

        # Если нужно посмотреть распределение по каждому referrer
        referral_distribution = defaultdict(int)
        for user in users_with_referrer:
            referral_distribution[user.referrer.email] += 1

        return {
            'total_referrals': total_referrals,
            'referral_distribution': dict(referral_distribution),
        }

    @staticmethod
    def get_conversations_per_user_stats():
        """
        Возвращает статистику по количеству диалогов на пользователя
        """
        total_users = User.objects.count()
        total_conversations = Conversation.objects.count()

        if total_users == 0:
            avg_conversations = 0
        else:
            avg_conversations = round(total_conversations / total_users, 2)

        return {
            "total_users": total_users,
            "total_conversations": total_conversations,
            "avg_conversations_per_user": avg_conversations
        }