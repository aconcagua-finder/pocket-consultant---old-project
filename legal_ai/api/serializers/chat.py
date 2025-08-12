from rest_framework import serializers
from legal_ai.chat.models import Conversation, Message


class MessageSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    content = serializers.CharField()
    is_user = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    citations = serializers.ListField(child=serializers.CharField())
    latest_rating = serializers.CharField(allow_null=True)
    comment = serializers.CharField(allow_null=True)

class ConversationDetailSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    messages = MessageSerializer(many=True)