from django.urls import path
from .views import PromoCodeView

app_name = 'api'

urlpatterns = [
    path('promo-code/', PromoCodeView.as_view(), name='promo-code'),
]