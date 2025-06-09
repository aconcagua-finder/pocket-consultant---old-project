from django.urls import path
from . import views

app_name = 'chat'

urlpatterns = [
    path('', views.chat_view, name='chat'),
    path('send/', views.send_message, name='send_message'),
    path('history/<int:conversation_id>/', views.get_conversation_history, name='conversation_history'),
] 