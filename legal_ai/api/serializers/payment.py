from rest_framework import serializers

class PromoCodeSerializer(serializers.Serializer):
    promo_code = serializers.CharField()


class PaymentCheckoutSerializer(serializers.Serializer):
    tariff_name = serializers.CharField()
    period = serializers.ChoiceField(choices=['monthly', 'yearly'])
    save_payment_method = serializers.BooleanField(default=False)
