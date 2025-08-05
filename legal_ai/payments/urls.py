from django.urls import path

from legal_ai.payments.views import SuccessPaymentPageView, TariffAdded #, yookassa_webhook

app_name = 'payments'

urlpatterns = [
    path('success_payment/', SuccessPaymentPageView.as_view(), name='success_payment'),
    path('add_tariff/', TariffAdded.as_view(), name='add_tariff'),
]
