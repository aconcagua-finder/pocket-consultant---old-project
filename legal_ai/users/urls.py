from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from .views import SubmitFeedbackView

# app_name = 'users'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('apply_promo/', views.apply_promo, name='apply_promo'),
    path('manage_auto_subscription/', views.manage_auto_subscription, name='manage_auto_subscription'),
    path('submit_feedback/', SubmitFeedbackView.as_view(), name='submit_feedback'),

    # Маршруты для восстановления пароля
    path('password_reset/', auth_views.PasswordResetView.as_view(
        template_name='users/password_reset_form.html',
        success_url='done/'
    ),
         name='password_reset'),
    path('password_reset/done/',
         auth_views.PasswordResetDoneView.as_view(template_name='users/password_reset_done.html'),
         name='password_reset_done'),
    path('reset/<uidb64>/<token>/',
         auth_views.PasswordResetConfirmView.as_view(
             template_name='users/password_reset_confirm.html',
             success_url='/users/reset/done/'
         ),
         name='password_reset_confirm'),
    path('reset/done/',
         auth_views.PasswordResetCompleteView.as_view(template_name='users/password_reset_complete.html'),
         name='password_reset_complete'),

] 