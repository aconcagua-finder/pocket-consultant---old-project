from django.core.management.base import BaseCommand
from legal_ai.payments.models import Tariff


class Command(BaseCommand):
    help = 'Creates default tariffs for the application'

    def handle(self, *args, **options):
        # Создаем тариф Freemium
        freemium, created = Tariff.objects.get_or_create(
            name='Freemium',
            defaults={
                'description': 'Базовый бесплатный тариф',
                'price_per_month': 0,
                'price_per_year': 0,
                'query_limit': 30
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f'Successfully created tariff: {freemium.name}'))
        else:
            self.stdout.write(self.style.WARNING(f'Tariff already exists: {freemium.name}'))

        # Создаем тариф Promo
        promo, created = Tariff.objects.get_or_create(
            name='Promo',
            defaults={
                'description': 'Промо тариф с расширенными возможностями',
                'price_per_month': 0,
                'price_per_year': 0,
                'query_limit': 300
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f'Successfully created tariff: {promo.name}'))
        else:
            self.stdout.write(self.style.WARNING(f'Tariff already exists: {promo.name}'))

        self.stdout.write(self.style.SUCCESS('Default tariffs setup completed'))