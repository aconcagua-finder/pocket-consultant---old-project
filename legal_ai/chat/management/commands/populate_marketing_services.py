# -*- coding: utf-8 -*-
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from django.core.management.base import BaseCommand
from legal_ai.chat.models_marketing import MarketingServiceCategory


class Command(BaseCommand):
    help = 'Заполняет базу данных категориями услуг для кросс-маркетинга'

    def handle(self, *args, **options):
        # Услуги ЦФУГРУПП.РФ
        cfu_services = [
            {
                'name': 'Налоговый аудит',
                'keywords': 'налоговый аудит, проверка налогов, аудит налогообложения, налоговая проверка компании',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/nalogoviy-audit?utm_source=pocket_consultant',
                'service_title': 'Налоговый аудит',
                'domain_type': 'cfu',
            },
            {
                'name': 'Налоговое планирование',
                'keywords': 'налоговое планирование, планирование налогов, оптимизация налогообложения',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/nalogovoe-planirovanie?utm_source=pocket_consultant',
                'service_title': 'Налоговое планирование',
                'domain_type': 'cfu',
            },
            {
                'name': 'Оптимизация налогов бизнеса',
                'keywords': 'оптимизация налогов, снижение налогов, налоговая оптимизация бизнеса, уменьшение налоговой нагрузки',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/nalogovoe-planirovanie?utm_source=pocket_consultant',
                'service_title': 'Оптимизация налогов бизнеса',
                'domain_type': 'cfu',
            },
            {
                'name': 'Помощь при налоговых проверках',
                'keywords': 'налоговая проверка, помощь при проверке, выездная проверка, камеральная проверка, защита при проверке',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/nalogovaya-proverka?utm_source=pocket_consultant',
                'service_title': 'Помощь при налоговых проверках',
                'domain_type': 'cfu',
            },
            {
                'name': 'Сопровождение налоговых споров',
                'keywords': 'налоговый спор, спор с налоговой, арбитраж налоговый, суд с налоговой, обжалование решения налоговой',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/nalogovye-spory?utm_source=pocket_consultant',
                'service_title': 'Сопровождение налоговых споров',
                'domain_type': 'cfu',
            },
            {
                'name': 'Структурирование сделок',
                'keywords': 'структурирование сделок, структура сделки, налоговое структурирование, оформление сделок',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/nalogovoe-strukturirovanie?utm_source=pocket_consultant',
                'service_title': 'Структурирование сделок',
                'domain_type': 'cfu',
            },
            {
                'name': 'Налоговая оптимизация для селлеров',
                'keywords': 'селлер, маркетплейс, налоги селлера, wildberries налоги, ozon налоги, налоги на маркетплейсе',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/nalogkonsalting-dlya-sellerov?utm_source=pocket_consultant',
                'service_title': 'Налоговая оптимизация для селлеров',
                'domain_type': 'cfu',
            },
            {
                'name': 'Due Diligence для компании',
                'keywords': 'due diligence, дью дилидженс, проверка компании, проверка контрагента, анализ рисков',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/due-diligence?utm_source=pocket_consultant',
                'service_title': 'Due Diligence для компании',
                'domain_type': 'cfu',
            },
            {
                'name': 'Банкротство юридических лиц',
                'keywords': 'банкротство, ликвидация компании, банкротство юрлица, закрытие бизнеса, несостоятельность',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/bankrotstvo-yurlic-i-predpriyatiy?utm_source=pocket_consultant',
                'service_title': 'Банкротство юридических лиц',
                'domain_type': 'cfu',
            },
            {
                'name': 'Налоговая амнистия',
                'keywords': 'налоговая амнистия, амнистия капиталов, декларирование активов, легализация капитала',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/nalogovaya-amnistiya?utm_source=pocket_consultant',
                'service_title': 'Налоговая амнистия',
                'domain_type': 'cfu',
            },
            {
                'name': 'Защита франшиз от претензий по дроблению бизнеса',
                'keywords': 'франшиза, дробление бизнеса, защита франшизы, претензии налоговой франшиза',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/zashchita-franshiz?utm_source=pocket_consultant',
                'service_title': 'Защита франшиз от претензий по дроблению бизнеса',
                'domain_type': 'cfu',
            },
            {
                'name': 'Подготовка ответов на требования ФНС',
                'keywords': 'требование налоговой, ответ на требование, требование ФНС, запрос налоговой, пояснения в налоговую',
                'service_url': 'https://xn--c1ayacncdp.xn--p1ai/podgotovka-otvetov-na-trebovaniya-nalogovoj?utm_source=pocket_consultant',
                'service_title': 'Подготовка ответов на требования ФНС',
                'domain_type': 'cfu',
            },
        ]

        # Услуги cfunalog.ru
        cfunalog_services = [
            {
                'name': 'Аутсорсинг бухгалтерии',
                'keywords': 'аутсорсинг бухгалтерии, бухгалтерское обслуживание, ведение бухгалтерии, бухгалтер на аутсорсе',
                'service_url': 'https://cfunalog.ru/autsorsing-buhgalterii?utm_source=pocket_consultant',
                'service_title': 'Аутсорсинг бухгалтерии',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Кадровый учет',
                'keywords': 'кадровый учет, кадровое делопроизводство, учет кадров, кадровые документы',
                'service_url': 'https://cfunalog.ru/kadroviy-uchet?utm_source=pocket_consultant',
                'service_title': 'Кадровый учет',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Расчёт заработной платы',
                'keywords': 'расчет зарплаты, расчет заработной платы, начисление зарплаты, зарплатный проект',
                'service_url': 'https://cfunalog.ru/raschet-zarplaty?utm_source=pocket_consultant',
                'service_title': 'Расчёт заработной платы',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Восстановление бухгалтерского учета',
                'keywords': 'восстановление учета, восстановление бухгалтерии, восстановление бухучета, исправление ошибок в учете',
                'service_url': 'https://cfunalog.ru/vosstanovlenie-buhucheta?utm_source=pocket_consultant',
                'service_title': 'Восстановление бухгалтерского учета',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Бухгалтерия на маркетплейсах',
                'keywords': 'бухгалтерия маркетплейс, учет на маркетплейсе, бухгалтер для wildberries, бухгалтер для ozon',
                'service_url': 'https://cfunalog.ru/buhgalteriya-na-marketpleysah?utm_source=pocket_consultant',
                'service_title': 'Бухгалтерия на маркетплейсах',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Первичный документооборот',
                'keywords': 'первичные документы, документооборот, первичка, учет документов',
                'service_url': 'https://cfunalog.ru/pervichniy-dokumentooborot?utm_source=pocket_consultant',
                'service_title': 'Первичный документооборот',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Оформление декларации на импорт',
                'keywords': 'декларация на импорт, импортная декларация, таможенная декларация, оформление импорта',
                'service_url': 'https://cfunalog.ru/deklaraciya-na-import?utm_source=pocket_consultant',
                'service_title': 'Оформление декларации на импорт',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Сдача электронной отчетности',
                'keywords': 'электронная отчетность, сдача отчетности, налоговая отчетность, отчеты в налоговую',
                'service_url': 'https://cfunalog.ru/elektronnaya-otchetnost?utm_source=pocket_consultant',
                'service_title': 'Сдача электронной отчетности',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Перевод бизнеса на УСН 1%',
                'keywords': 'УСН 1%, упрощенка 1%, перевод на УСН, снижение налогов до 1%',
                'service_url': 'https://cfunalog.ru/usn1?utm_source=pocket_consultant',
                'service_title': 'Перевод бизнеса на УСН 1%',
                'domain_type': 'cfunalog',
                'has_promo': True,
                'promo_code': 'POCKET',
                'promo_text': 'По вашему запросу я могу рекомендовать услугу компании "Центр Финансового Управления" - [Перевод бизнеса на УСН 1%](https://cfunalog.ru/usn1?utm_source=pocket_consultant). Назовите менеджеру отдела продаж промокод POCKET и вы получите дополнительную скидку в 5-10% в зависимости от сложности запроса.'
            },
            {
                'name': 'Разблокировка счёта по 115-ФЗ',
                'keywords': 'блокировка счета, 115-ФЗ, разблокировка счета, заморозка счета, блокировка банком',
                'service_url': 'https://cfunalog.ru/unlock115fz?utm_source=pocket_consultant',
                'service_title': 'Разблокировка счёта по 115-ФЗ',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Оформление резидентства в Сколково',
                'keywords': 'Сколково, резидент Сколково, резидентство Сколково, стать резидентом Сколково',
                'service_url': 'https://cfunalog.ru/rezidentstvo-skolkovo?utm_source=pocket_consultant',
                'service_title': 'Оформление резидентства в Сколково',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Ликвидация юридического лица',
                'keywords': 'ликвидация ООО, закрытие ООО, ликвидация компании, закрытие юрлица',
                'service_url': 'https://cfunalog.ru/likvidatsiya-yurlitsa?utm_source=pocket_consultant',
                'service_title': 'Ликвидация юридического лица',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'Получение статуса IT-компании',
                'keywords': 'IT компания, статус IT, льготы IT, налоги IT компания, аккредитация IT',
                'service_url': 'https://cfunalog.ru/status-it-kompanii?utm_source=pocket_consultant',
                'service_title': 'Получение статуса IT-компании',
                'domain_type': 'cfunalog',
            },
            {
                'name': 'УСН 1% для селлеров на маркетплейсах',
                'keywords': 'УСН селлер, налоги селлера 1%, упрощенка для маркетплейса, УСН для wildberries, УСН для ozon',
                'service_url': 'https://cfunalog.ru/usn1-dlya-sellerov?utm_source=pocket_consultant',
                'service_title': 'УСН 1% для селлеров на маркетплейсах',
                'domain_type': 'cfunalog',
                'has_promo': True,
                'promo_code': 'POCKET',
                'promo_text': 'По вашему запросу я могу рекомендовать услугу компании "Центр Финансового Управления" - [УСН 1% для селлеров на маркетплейсах](https://cfunalog.ru/usn1-dlya-sellerov?utm_source=pocket_consultant). Назовите менеджеру отдела продаж промокод POCKET и вы получите дополнительную скидку в 5-10% в зависимости от сложности запроса.'
            },
        ]

        # Объединяем все сервисы
        all_services = cfu_services + cfunalog_services

        # Создаем или обновляем записи
        for service_data in all_services:
            category, created = MarketingServiceCategory.objects.update_or_create(
                name=service_data['name'],
                domain_type=service_data['domain_type'],
                defaults={
                    'keywords': service_data['keywords'],
                    'service_url': service_data['service_url'],
                    'service_title': service_data['service_title'],
                    'is_active': True,
                    'has_promo': service_data.get('has_promo', False),
                    'promo_code': service_data.get('promo_code', ''),
                    'promo_text': service_data.get('promo_text', ''),
                }
            )
            
            if created:
                print(f'Created: {category.name}')
            else:
                print(f'Updated: {category.name}')

        total = MarketingServiceCategory.objects.count()
        print(f'\nTotal services in database: {total}')