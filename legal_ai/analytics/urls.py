from django.urls import path
from legal_ai.analytics.views import dashboard, view_conversation

app_name = 'analytics'

urlpatterns = [
    path('dashboard/', dashboard, name='dashboard'),
    path('conversation/<int:conversation_id>/', view_conversation, name='view_conversation'),
]