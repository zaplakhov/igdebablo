"""
Синхронный клиент для работы с Wildberries Statistics API
Используется для Celery задач (синхронный код)

Примечание: финансовый PnL загружается через Finance API
https://finance-api.wildberries.ru/api/finance/v1/sales-reports/detailed

Документация: https://dev.wildberries.ru/openapi/financial-reports-and-accounting
"""
import requests
import time
import warnings
import base64
import json
import logging
import certifi
from typing import Callable, List, Dict, Optional
from functools import wraps
from datetime import date, datetime

logger = logging.getLogger(__name__)

# Подавляем предупреждения о небезопасных SSL запросах
warnings.filterwarnings('ignore', message='Unverified HTTPS request')


class WBRateLimitError(Exception):
    """Ошибка rate limit WB с точным временем ожидания."""

    def __init__(self, retry_in_seconds: int, response=None):
        self.retry_in_seconds = max(int(retry_in_seconds), 1)
        self.response = response
        super().__init__(f"429 Too Many Requests (retry in {self.retry_in_seconds}s)")


def is_test_token(api_key: str) -> bool:
    """
    Проверяет, является ли токен тестовым
    
    Args:
        api_key: API токен Wildberries (JWT)
        
    Returns:
        True если токен тестовый, False иначе
    """
    try:
        parts = api_key.split('.')
        if len(parts) != 3:
            return False
        
        payload = parts[1]
        padding = len(payload) % 4
        if padding:
            payload += '=' * (4 - padding)
        
        decoded = base64.urlsafe_b64decode(payload)
        data = json.loads(decoded)
        
        return data.get("t", False) is True
    except Exception:
        return False


def retry_request(max_retries: int = 10, initial_delay: int = 1):
    """
    Декоратор для обработки ошибки 429 (Too Many Requests) с экспоненциальной задержкой
    
    Args:
        max_retries: Максимальное количество попыток
        initial_delay: Начальная задержка в секундах
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            last_exception = None
            on_rate_limit = kwargs.get("on_rate_limit")

            def get_wait_time(response, attempt: int) -> int:
                """Подбирает паузу по заголовкам WB rate limit."""
                for header_name in ("X-Ratelimit-Retry", "Retry-After", "X-Ratelimit-Reset"):
                    raw_value = response.headers.get(header_name) if response else None
                    if not raw_value:
                        continue
                    try:
                        return max(int(float(raw_value)), 1)
                    except (TypeError, ValueError):
                        continue

                return max(delay * (2 ** attempt), 1)
            
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except requests.exceptions.HTTPError as e:
                    if e.response.status_code == 429:
                        # Rate limit exceeded - ждем с экспоненциальной задержкой
                        wait_time = get_wait_time(e.response, attempt)
                        if attempt < max_retries - 1:
                            if callable(on_rate_limit):
                                try:
                                    on_rate_limit(wait_time, attempt + 1, max_retries, e.response)
                                except Exception:
                                    logger.warning("[WB API] Ошибка callback on_rate_limit", exc_info=True)
                            logger.warning(
                                "[WB API] 429 Too Many Requests. Ожидание %s сек. перед повтором (%s/%s)",
                                wait_time,
                                attempt + 1,
                                max_retries,
                            )
                            time.sleep(wait_time)
                            last_exception = e
                            continue
                        else:
                            raise WBRateLimitError(wait_time, response=e.response) from e
                    else:
                        # Другая HTTP ошибка - пробрасываем дальше
                        raise
                except WBRateLimitError:
                    raise
                except Exception as e:
                    # Другие ошибки - пробрасываем дальше
                    raise
            
            if last_exception:
                raise last_exception
            raise Exception("Unexpected error in retry_request")
        
        return wrapper
    return decorator


class WBStatsClient:
    """Синхронный клиент для взаимодействия с Wildberries Statistics API"""

    BASE_URL = "https://statistics-api.wildberries.ru"
    BASE_URL_SANDBOX = "https://statistics-api-sandbox.wildberries.ru"
    FINANCE_API_URL = "https://finance-api.wildberries.ru"
    DEFAULT_INTERVAL_SECONDS = 2

    def __init__(self, api_key: str):
        """
        Инициализация клиента
        
        Args:
            api_key: API токен Wildberries
        """
        self.api_key = api_key
        self.is_test = is_test_token(api_key)
        self.base_url = self.BASE_URL_SANDBOX if self.is_test else self.BASE_URL

        # Создаем сессию requests
        self.session = requests.Session()
        self.session.headers.update({"Authorization": api_key})
        self.session.verify = certifi.where()  # Используем сертификаты доверенного CA bundle
        self.next_allowed_at = 0.0

    @staticmethod
    def _extract_wait_seconds(response) -> int | None:
        """Извлекает задержку из заголовков rate limit WB."""
        if not response:
            return None

        for header_name in ("X-Ratelimit-Retry", "Retry-After", "X-Ratelimit-Reset"):
            raw_value = response.headers.get(header_name)
            if not raw_value:
                continue
            try:
                return max(int(float(raw_value)), 1)
            except (TypeError, ValueError):
                continue

        return None

    def _wait_for_rate_limit_slot(self) -> None:
        """Соблюдает паузу между запросами, если WB попросил подождать."""
        now = time.time()
        wait_seconds = self.next_allowed_at - now
        if wait_seconds > 0:
            logger.info("[WB API] Ожидание %.2f сек. перед следующим запросом", wait_seconds)
            time.sleep(wait_seconds)

    def _remember_rate_limit(self, response) -> None:
        """Запоминает, когда можно делать следующий запрос."""
        wait_seconds = self._extract_wait_seconds(response)
        now = time.time()

        if response.status_code == 429 and wait_seconds:
            self.next_allowed_at = max(self.next_allowed_at, now + wait_seconds)
            return

        remaining = response.headers.get("X-Ratelimit-Remaining")
        if remaining is not None:
            try:
                if int(remaining) <= 0 and wait_seconds:
                    self.next_allowed_at = max(self.next_allowed_at, now + wait_seconds)
                    return
            except (TypeError, ValueError):
                pass

        self.next_allowed_at = max(self.next_allowed_at, now + self.DEFAULT_INTERVAL_SECONDS)

    @retry_request(max_retries=10, initial_delay=1)
    def get_sales_report(
        self,
        date_from: str,
        date_to: str,
        limit: int = 100000,
        rrdid: int = 0,
        on_rate_limit: Optional[Callable[[int, int, int, Optional[requests.Response]], None]] = None,
    ) -> List[Dict]:
        """
        Получение детального отчета о продажах за период
        Метод /api/finance/v1/sales-reports/detailed

        Поддерживает пагинацию через параметр rrdId

        Args:
            date_from: Дата начала периода (формат: YYYY-MM-DD)
            date_to: Дата окончания периода (формат: YYYY-MM-DD)
            limit: Лимит записей (максимум 100000)
            rrdid: ID строки отчета для пагинации (0 для начала)

        Returns:
            Список записей отчета
        """
        endpoint = f"{self.FINANCE_API_URL}/api/finance/v1/sales-reports/detailed"
        payload = {
            "dateFrom": date_from,
            "dateTo": date_to,
            "limit": limit,
            "rrdId": rrdid,
            "period": "daily",
        }

        logger.info(f"[WB API] Запрос: {endpoint}")
        logger.info(f"[WB API] Параметры: {payload}")
        logger.info(f"[WB API] Base URL: {self.FINANCE_API_URL}")
        logger.info(f"[WB API] Токен (первые 10 символов): {self.api_key[:10]}...")

        self._wait_for_rate_limit_slot()
        response = self.session.post(endpoint, json=payload, timeout=30)
        self._remember_rate_limit(response)

        logger.info(f"[WB API] Статус код: {response.status_code}")
        logger.info(f"[WB API] Размер ответа: {len(response.content)} байт")

        if response.status_code == 429:
            raise requests.exceptions.HTTPError("429 Too Many Requests", response=response)

        if response.status_code in (401, 403) and "token scope not allowed" in response.text.lower():
            raise requests.exceptions.HTTPError(
                "WB Finance API: у токена нет доступа к финансовым отчётам. "
                "Подключите токен Wildberries с категорией 'Финансы'.",
                response=response,
            )

        response.raise_for_status()

        # Обработка пустого ответа (204 No Content или пустой body)
        if response.status_code == 204 or not response.content:
            logger.info(f"[WB API] Пустой ответ (204) или отсутствие контента")
            return []

        try:
            data = response.json()
        except requests.exceptions.JSONDecodeError as e:
            logger.error(f"[WB API] Ошибка декодирования JSON: {e}")
            logger.error(f"[WB API] Контент ответа: {response.text[:500]}")
            return []

        logger.info(f"[WB API] Тип данных: {type(data)}")

        # API может возвращать данные как список или объект с данными
        if isinstance(data, list):
            logger.info(f"[WB API] Получен список: {len(data)} записей")
            return data
        elif isinstance(data, dict):
            logger.info(f"[WB API] Получен словарь с ключами: {list(data.keys())}")
            result = data.get("data", [])
            logger.info(f"[WB API] Поле 'data': {len(result)} записей")
            # Логируем первые 5 записей для отладки
            if result:
                logger.info(f"[WB API] Первые записи (первые 2): {result[:2]}")
            return result
        else:
            logger.warning(f"[WB API] Неожиданный тип данных: {type(data)}")
            return []

    @retry_request(max_retries=10, initial_delay=1)
    def get_storage_report(self, date_from: str, date_to: str) -> List[Dict]:
        """
        Получение данных о хранении товаров
        Метод /api/v1/supplier/report/paid_storage
        
        Args:
            date_from: Дата начала периода (формат: YYYY-MM-DD)
            date_to: Дата окончания периода (формат: YYYY-MM-DD)
            
        Returns:
            Список записей о хранении
        """
        endpoint = f"{self.base_url}/api/v1/supplier/report/paid_storage"
        params = {
            "dateFrom": date_from,
            "dateTo": date_to,
        }
        
        self._wait_for_rate_limit_slot()
        response = self.session.get(endpoint, params=params, timeout=30)
        self._remember_rate_limit(response)
        
        if response.status_code == 429:
            raise requests.exceptions.HTTPError("429 Too Many Requests", response=response)
        
        response.raise_for_status()
        
        # Обработка пустого ответа (204 No Content или пустой body)
        if response.status_code == 204 or not response.content:
            return []
            
        try:
            data = response.json()
        except requests.exceptions.JSONDecodeError:
            return []
        
        # API может возвращать данные как список или объект с данными
        if isinstance(data, list):
            return data
        elif isinstance(data, dict):
            return data.get("data", [])
        else:
            return []

    def close(self):
        """Закрытие сессии"""
        self.session.close()

    def __enter__(self):
        """Контекстный менеджер - вход"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Контекстный менеджер - выход"""
        self.close()
