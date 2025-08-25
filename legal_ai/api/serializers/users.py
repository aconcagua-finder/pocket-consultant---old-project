from rest_framework import serializers


class UserProfileSerializer(serializers.Serializer):
    tariff_name = serializers.CharField()
    tariff_query_limit = serializers.IntegerField()
    tariff_start_date = serializers.DateTimeField()
    tariff_expiration_date = serializers.DateTimeField()
    referrer_query_quantity = serializers.IntegerField()
    base_query_quantity = serializers.IntegerField()
    auto_subscription = serializers.BooleanField()
    promo_code = serializers.CharField(allow_blank=True, required=False)
    referral_link = serializers.CharField(allow_blank=True, required=False)
    user_email = serializers.EmailField()


class FeedbackSerializer(serializers.Serializer):
    comment = serializers.CharField()

