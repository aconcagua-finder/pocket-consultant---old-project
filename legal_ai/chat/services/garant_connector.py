import requests
from typing import List, Dict

# TODO вынести токен в .env и импортировать его из settings
class GarantAPIClient:
    """
    Класс-коннектор для работы с API Гарант (версия 1.8)
    Документация: https://api.garant.ru/v1/
    """

    GARANT_BASE_URL = "https://api.garant.ru/v1"

    def __init__(self, token: str):
        """
        Инициализация клиента с OAuth-токеном.
        :param token: OAuth-токен, выданный Гарант
        """
        self.token = token
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _request(self, method: str, url: str, **kwargs) -> requests.Response:
        """
        Универсальный метод для HTTP-запросов с обработкой ошибок.
        """
        try:
            response = requests.request(method, url, headers=self.headers, **kwargs)
            if response.status_code == 401:
                raise Exception("Ошибка авторизации: неверный или просроченный токен")
            if response.status_code == 403:
                raise Exception("Нет прав на доступ к ресурсу")
            if response.status_code == 400:
                error_detail = response.json().get("error", "Некорректный запрос")
                raise Exception(f"Ошибка 400: {error_detail}")
            if response.status_code == 423:
                raise Exception("Превышен лимит запросов по API")
            if response.status_code == 429:
                raise Exception("Слишком много запросов. Ограничение: 20 запросов в секунду")

            return response
        except requests.exceptions.RequestException as e:
            raise Exception(f"Ошибка сети: {str(e)}")

    # --- МЕТОД: ПОИСК ---
    def search(self, text: str, kind: List[str] = None, count: int = 10,
               sort: int = 0, sort_order: int = 0, is_query: bool = False) -> Dict:
        """
        Поиск документов по тексту или запросу на языке запросов.
        :param text: поисковая фраза или запрос
        :param kind: типы документов (001, 002, 003, 004)
        :param count: количество документов (1–50)
        :param sort: способ сортировки (0=по релевантности, 1=по дате и т.д.)
        :param sort_order: направление (0=по убыванию, 1=по возрастанию)
        :param is_query: если True, text интерпретируется как язык запросов
        :return: JSON-ответ с документами
        """
        payload = {
            "text": text,
            "count": count,
            "kind": kind or ["001", "002"],
            "sort": sort,
            "sortOrder": sort_order,
            "isQuery": is_query
        }
        url = f"{self.GARANT_BASE_URL}/search"
        response = self._request("POST", url, json=payload)
        return response.json()

    # --- МЕТОД: ПОЛУЧЕНИЕ ВХОЖДЕНИЙ ---
    def get_snippets(self, topic: int, text: str = None, correspondent_topic: int = None, correspondent_entry: int = None) -> Dict:
        """
        Получение номеров блоков, где встречается текст или ссылка на документ.
        Можно использовать либо text, либо correspondent.
        :param topic: номер документа
        :param text: поисковая фраза
        :param correspondent_topic: номер документа-корреспондента
        :param correspondent_entry: номер блока корреспондента
        :return: JSON с вхождениями
        """
        payload = {"topic": topic}
        if text:
            payload["text"] = text
        elif correspondent_topic:
            payload["correspondent"] = {
                "topic": correspondent_topic,
                "entry": correspondent_entry or 0
            }
        else:
            raise ValueError("Укажите либо text, либо correspondent_topic")

        url = f"{self.GARANT_BASE_URL}/snippets"
        response = self._request("POST", url, json=payload)
        return response.json()

    # --- МЕТОД: ПРОСТАНОВКА ССЫЛОК ---
    def find_hyperlinks(self, text: str, base_url: str = "https://internet.garant.ru") -> Dict:
        """
        Расстановка гиперссылок на нормативные акты в тексте.
        :param text: текст (plain или HTML)
        :param base_url: базовый URL для формирования ссылок
        :return: HTML с расставленными ссылками
        """
        payload = {
            "text": text,
            "baseUrl": base_url
        }
        url = f"{self.GARANT_BASE_URL}/find-hyperlinks"
        response = self._request("POST", url, json=payload)
        return response.json()

    # --- МЕТОД: ЭКСПОРТ ДОКУМЕНТА В HTML ---
    def export_document_html(self, topic: int) -> Dict:
        """
        Получение документа в формате HTML (по частям).
        :param topic: номер документа
        :return: JSON с массивом страниц
        """
        url = f"{self.GARANT_BASE_URL}/topic/{topic}/html"
        response = self._request("GET", url)
        return response.json()

    # --- МЕТОД: ЭКСПОРТ БЛОКА В HTML ---
    def export_block_html(self, topic: int, entry: int) -> Dict:
        """
        Получение фрагмента документа (блока) в формате HTML.
        :param topic: номер документа
        :param entry: номер блока
        :return: HTML-текст блока
        """
        url = f"{self.GARANT_BASE_URL}/topic/{topic}/entry/{entry}/html"
        response = self._request("GET", url)
        return response.json()

    # --- МЕТОД: ЭКСПОРТ ДОКУМЕНТА В PDF ---
    def export_document_pdf(self, topic: int, output_path: str):
        """
        Скачивание документа в формате PDF.
        :param topic: номер документа
        :param output_path: путь для сохранения файла
        """
        url = f"{self.GARANT_BASE_URL}/topic/{topic}/download-pdf"
        response = self._request("GET", url)
        with open(output_path, 'wb') as f:
            f.write(response.content)

    # --- МЕТОД: ЭКСПОРТ ДОКУМЕНТА В RTF ---
    def export_document_rtf(self, topic: int, output_path: str):
        """
        Скачивание документа в формате RTF.
        :param topic: номер документа
        :param output_path: путь для сохранения файла
        """
        url = f"{self.GARANT_BASE_URL}/topic/{topic}/download"
        response = self._request("GET", url)
        with open(output_path, 'wb') as f:
            f.write(response.content)

    # --- МЕТОД: ЭКСПОРТ ДОКУМЕНТА В ODT ---
    def export_document_odt(self, topic: int, output_path: str):
        """
        Скачивание документа в формате ODT.
        :param topic: номер документа
        :param output_path: путь для сохранения файла
        """
        url = f"{self.GARANT_BASE_URL}/topic/{topic}/download-odt"
        response = self._request("GET", url)
        with open(output_path, 'wb') as f:
            f.write(response.content)

    # --- МЕТОД: ИНФОРМАЦИЯ О ДОКУМЕНТЕ ---
    def get_document_info(self, topic: int) -> Dict:
        """
        Получение метаданных документа.
        :param topic: номер документа
        :return: JSON с атрибутами документа
        """
        url = f"{self.GARANT_BASE_URL}/topic/{topic}"
        response = self._request("GET", url)
        return response.json()

    # --- МЕТОД: ДОКУМЕНТЫ НА КОНТРОЛЕ ---
    def check_modified_documents(self, topics: List[int], mod_date: str, need_events: bool = False) -> Dict:
        """
        Проверка, были ли изменения в документах с указанной даты.
        :param topics: список номеров документов
        :param mod_date: дата в формате "ГГГГ-ММ-ДД"
        :param need_events: возвращать ли историю событий
        :return: JSON со статусами изменений
        """
        if len(topics) > 100:
            raise ValueError("Можно проверить не более 100 документов за один запрос")

        payload = {
            "topics": topics,
            "modDate": mod_date,
            "needEvents": need_events
        }
        url = f"{self.GARANT_BASE_URL}/find-modified"
        response = self._request("POST", url, json=payload)
        return response.json()

    # --- МЕТОД: ФРАГМЕНТЫ НА КОНТРОЛЕ ---
    def check_modified_fragments(self, url_array: List[str], from_date: str, need_events: bool = False) -> Dict:
        """
        Проверка изменений во фрагментах (по ссылкам).
        :param url_array: список ссылок на фрагменты
        :param from_date: дата в формате "ГГГГ-ММ-ДД"
        :param need_events: включать ли события
        :return: JSON с результатами
        """
        payload = {
            "fromDate": from_date,
            "urlArray": url_array,
            "needEvents": need_events
        }
        url = f"{self.GARANT_BASE_URL}/block-on-control/changed"
        response = self._request("POST", url, json=payload)
        return response.json()

    # --- МЕТОД: ЛЕНТА ПРАЙМ ---
    def get_prime_news(self, categories: List[int], from_date: str, to_date: str = None, sort: int = 1) -> Dict:
        """
        Получение новостей из ленты ПРАЙМ.
        :param categories: список ID категорий
        :param from_date: начальная дата
        :param to_date: конечная дата (по умолчанию — сегодня)
        :param sort: способ сортировки (1=по дате документа, 2=по дате новости)
        :return: JSON с новостями
        """
        if not categories:
            raise ValueError("Список категорий не может быть пустым")

        payload = {
            "categories": categories,
            "fromDate": from_date,
            "sort": sort
        }
        if to_date:
            payload["toDate"] = to_date

        url = f"{self.GARANT_BASE_URL}/prime/create-news"
        response = self._request("POST", url, json=payload)
        return response.json()

    # --- МЕТОД: АНАЛИЗ ТЕКСТА (СУТЯЖНИК) ---
    def sutyazhnik_search(self, text: str, count: int = 10, kind: List[str] = None) -> Dict:
        """
        Поиск судебной практики по тексту (аналог Сутяжника).
        :param text: текст документа
        :param count: количество результатов (1–1000)
        :param kind: типы судов (301, 302, 303)
        :return: JSON с найденными делами
        """
        payload = {
            "text": text,
            "count": count,
            "kind": kind or ["301", "302"]
        }
        url = f"{self.GARANT_BASE_URL}/sutyazhnik-search"
        response = self._request("POST", url, json=payload)
        return response.json()
