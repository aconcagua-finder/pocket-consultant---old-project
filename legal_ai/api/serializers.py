from rest_framework import serializers

class PromoCodeSerializer(serializers.Serializer):
    promo_code = serializers.CharField(max_length=50)