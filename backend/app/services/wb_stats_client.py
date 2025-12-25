"""
Синхронный клиент для работы с Wildberries Statistics API
Используется для Celery задач (синхронный код)
"""
import requests
import time
import warnings
import base64
import json
from typing import List, Dict, Optional
from functools import wraps
from datetime import date, datetime

# Подавляем предупреждения о небезопасных SSL запросах
warnings.filterwarnings('ignore', message='Unverified HTTPS request')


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
            
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except requests.exceptions.HTTPError as e:
                    if e.response.status_code == 429:
                        # Rate limit exceeded - ждем с экспоненциальной задержкой
                        if attempt < max_retries - 1:
                            wait_time = delay * (2 ** attempt)  # Экспоненциальная задержка
                            time.sleep(wait_time)
                            last_exception = e
                            continue
                        else:
                            raise Exception(f"Rate limit exceeded after {max_retries} attempts")
                    else:
                        # Другая HTTP ошибка - пробрасываем дальше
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
        self.session.verify = False  # Отключаем проверку SSL

    @retry_request(max_retries=10, initial_delay=1)
    def get_sales_report(
        self, 
        date_from: str, 
        date_to: str, 
        limit: int = 100000, 
        rrd_id: int = 0
    ) -> List[Dict]:
        """
        Получение детального отчета о продажах за период
        Метод /api/v1/supplier/reportDetailByPeriod
        
        Поддерживает пагинацию через параметр rrdid
        
        Args:
            date_from: Дата начала периода (формат: YYYY-MM-DD)
            date_to: Дата окончания периода (формат: YYYY-MM-DD)
            limit: Лимит записей (максимум 100000)
            rrd_id: ID для пагинации (0 для начала)
            
        Returns:
            Список записей отчета
        """
        endpoint = f"{self.base_url}/api/v1/supplier/reportDetailByPeriod"
        params = {
            "dateFrom": date_from,
            "dateTo": date_to,
            "limit": limit,
            "rrdid": rrd_id,
        }
        
        response = self.session.get(endpoint, params=params, timeout=30)
        
        # Проверяем статус код и обрабатываем 429
        if response.status_code == 429:
            raise requests.exceptions.HTTPError("429 Too Many Requests", response=response)
        
        response.raise_for_status()
        
        data = response.json()
        
        # API может возвращать данные как список или объект с данными
        if isinstance(data, list):
            return data
        elif isinstance(data, dict):
            return data.get("data", [])
        else:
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
        
        response = self.session.get(endpoint, params=params, timeout=30)
        
        # Проверяем статус код и обрабатываем 429
        if response.status_code == 429:
            raise requests.exceptions.HTTPError("429 Too Many Requests", response=response)
        
        response.raise_for_status()
        
        data = response.json()
        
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

