from django.urls import path
from . import views
from .views import SaveUsersFeedbackView

app_name = 'chat'

urlpatterns = [
    path('', views.chat_view, name='chat_view'),
    path('send/', views.send_message, name='send_message'),
    path('history/<int:conversation_id>/', views.get_conversation_history, name='conversation_history'),
    path('save_users_feedback/', SaveUsersFeedbackView.as_view(), name='save_users_feedback'),
    path('get_conversation_history/<int:conversation_id>/', views.get_conversation_history,
         name='get_conversation_history'),
]
