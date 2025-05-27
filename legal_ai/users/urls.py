from django.urls import path
from . import views
from .views import SubmitFeedbackView

app_name = 'users'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('apply_promo/', views.apply_promo, name='apply_promo'),
    path('manage_auto_subscription/', views.manage_auto_subscription, name='manage_auto_subscription'),
    path('submit_feedback/', SubmitFeedbackView.as_view(), name='submit_feedback')
] 