from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.landing, name='landing'),
    path('home/', views.home, name='home'),
    path('privacy/', views.privacy_policy, name='privacy'),
    path('offer/', views.offer, name='offer'),
] 