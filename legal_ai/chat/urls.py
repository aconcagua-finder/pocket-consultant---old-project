from django.urls import path
from . import views
from .views import SaveUsersFeedbackView


urlpatterns = [
    # Основные endpoints с полной функциональностью
    path('', views.chat_view, name='chat_view'),
    path('create_new_chat/', views.create_new_chat, name='create_new_chat'),
    path('send_message/', views.send_message, name='send_message'),
    path('get_conversation_history/<int:conversation_id>/', views.get_conversation_history, name='get_conversation_history'),
    path('save_users_feedback/', SaveUsersFeedbackView.as_view(), name='save_users_feedback'),
    # Управление чатами
    path('rename_conversation/<int:conversation_id>/', views.rename_conversation, name='rename_conversation'),
    path('delete_conversation/<int:conversation_id>/', views.delete_conversation, name='delete_conversation'),
    path('toggle_favorite/<int:conversation_id>/', views.toggle_favorite_conversation, name='toggle_favorite_conversation'),
]

