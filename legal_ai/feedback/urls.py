from django.urls import path
from . import views

app_name = 'feedback'

urlpatterns = [
    path('submit/', views.submit_feedback, name='submit'),
    path('stats/', views.feedback_stats, name='stats'),
    path('view/', views.view_feedback, name='view'),
] 