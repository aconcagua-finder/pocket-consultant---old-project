from rest_framework import serializers
from legal_ai.api.schemas.auth import LoginRequest

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField()

    def validate(self, data):
        return LoginRequest(**data)

class LogoutResponseSerializer(serializers.Serializer):
    pass