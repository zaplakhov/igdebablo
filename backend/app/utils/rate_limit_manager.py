"""
Единый менеджер rate-limiting для запросов к WB API

Реализует:
- Exponential backoff с jitter
- Централизованное управление лимитами
- Логирование всех retry попыток
"""

import asyncio
import random
import logging
from typing import Callable, TypeVar, Any
from functools import wraps

logger = logging.getLogger(__name__)

T = TypeVar('T')


class RateLimitError(Exception):
    """Ошибка превышения лимита запросов"""
    def __init__(self, message: str, retry_after: int = None):
        super().__init__(message)
        self.retry_after = retry_after


class RateLimitManager:
    """
    Единый менеджер rate-limiting для WB API
    
    Использует exponential backoff с jitter для повторных попыток
    при получении ошибок 429 (Too Many Requests) или 5xx.
    """
    
    # Настройки по умолчанию
    INITIAL_DELAY = 1.0       # Начальная задержка (секунды)
    MAX_DELAY = 300.0         # Максимальная задержка (5 минут)
    MULTIPLIER = 2.0          # Множитель для backoff
    MAX_RETRIES = 5           # Максимум попыток
    JITTER_FACTOR = 0.5       # Фактор случайного разброса (0-1)
    
    # Коды ошибок для retry
    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
    
    def __init__(
        self,
        initial_delay: float = None,
        max_delay: float = None,
        multiplier: float = None,
        max_retries: int = None,
        jitter_factor: float = None,
    ):
        """
        Инициализация менеджера
        
        Args:
            initial_delay: Начальная задержка
            max_delay: Максимальная задержка
            multiplier: Множитель backoff
            max_retries: Максимум попыток
            jitter_factor: Фактор случайности (0-1)
        """
        self.initial_delay = initial_delay or self.INITIAL_DELAY
        self.max_delay = max_delay or self.MAX_DELAY
        self.multiplier = multiplier or self.MULTIPLIER
        self.max_retries = max_retries or self.MAX_RETRIES
        self.jitter_factor = jitter_factor or self.JITTER_FACTOR
        
        # Статистика
        self.total_requests = 0
        self.total_retries = 0
        self.total_failures = 0
    
    def get_delay(self, attempt: int, retry_after: int = None) -> float:
        """
        Расчёт задержки с jitter
        
        Args:
            attempt: Номер попытки (начиная с 0)
            retry_after: Значение Retry-After из заголовка ответа
            
        Returns:
            Задержка в секундах
        """
        # Если сервер указал Retry-After, используем его
        if retry_after:
            base_delay = float(retry_after)
        else:
            # Exponential backoff
            base_delay = self.initial_delay * (self.multiplier ** attempt)
        
        # Ограничиваем максимальной задержкой
        base_delay = min(base_delay, self.max_delay)
        
        # Добавляем jitter
        jitter = base_delay * self.jitter_factor * random.random()
        
        return base_delay + jitter
    
    async def execute_with_retry(
        self,
        func: Callable[..., T],
        *args,
        **kwargs
    ) -> T:
        """
        Выполнение функции с retry и backoff
        
        Args:
            func: Асинхронная функция для выполнения
            *args: Позиционные аргументы
            **kwargs: Именованные аргументы
            
        Returns:
            Результат выполнения функции
            
        Raises:
            RateLimitError: При превышении максимума попыток
            Exception: Другие ошибки
        """
        import httpx
        
        self.total_requests += 1
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                result = await func(*args, **kwargs)
                return result
                
            except httpx.HTTPStatusError as e:
                status_code = e.response.status_code
                
                if status_code not in self.RETRYABLE_STATUS_CODES:
                    # Не retriable ошибка
                    raise
                
                last_exception = e
                self.total_retries += 1
                
                # Получаем Retry-After если есть
                retry_after = e.response.headers.get('Retry-After')
                retry_after_int = int(retry_after) if retry_after else None
                
                # Рассчитываем задержку
                delay = self.get_delay(attempt, retry_after_int)
                
                logger.warning(
                    f"Rate limit hit (HTTP {status_code}). "
                    f"Attempt {attempt + 1}/{self.max_retries}. "
                    f"Retrying in {delay:.2f}s..."
                )
                
                await asyncio.sleep(delay)
                
            except Exception as e:
                # Другие ошибки не повторяем
                raise
        
        # Все попытки исчерпаны
        self.total_failures += 1
        raise RateLimitError(
            f"Max retries ({self.max_retries}) exceeded",
            retry_after=int(self.get_delay(self.max_retries))
        )
    
    def execute_sync_with_retry(
        self,
        func: Callable[..., T],
        *args,
        **kwargs
    ) -> T:
        """
        Синхронная версия execute_with_retry
        
        Для использования в Celery tasks и других синхронных контекстах.
        """
        import time
        import httpx
        
        self.total_requests += 1
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                result = func(*args, **kwargs)
                return result
                
            except httpx.HTTPStatusError as e:
                status_code = e.response.status_code
                
                if status_code not in self.RETRYABLE_STATUS_CODES:
                    raise
                
                last_exception = e
                self.total_retries += 1
                
                retry_after = e.response.headers.get('Retry-After')
                retry_after_int = int(retry_after) if retry_after else None
                
                delay = self.get_delay(attempt, retry_after_int)
                
                logger.warning(
                    f"Rate limit hit (HTTP {status_code}). "
                    f"Attempt {attempt + 1}/{self.max_retries}. "
                    f"Retrying in {delay:.2f}s..."
                )
                
                time.sleep(delay)
                
            except Exception as e:
                raise
        
        self.total_failures += 1
        raise RateLimitError(
            f"Max retries ({self.max_retries}) exceeded"
        )
    
    def get_stats(self) -> dict:
        """Получение статистики"""
        return {
            "total_requests": self.total_requests,
            "total_retries": self.total_retries,
            "total_failures": self.total_failures,
            "retry_rate": (
                self.total_retries / self.total_requests 
                if self.total_requests > 0 else 0
            ),
        }
    
    def reset_stats(self):
        """Сброс статистики"""
        self.total_requests = 0
        self.total_retries = 0
        self.total_failures = 0


# Глобальный экземпляр для использования во всём приложении
default_rate_limit_manager = RateLimitManager()


def with_retry(
    max_retries: int = None,
    initial_delay: float = None,
):
    """
    Декоратор для автоматического retry с backoff
    
    Пример использования:
        @with_retry(max_retries=3)
        async def fetch_data():
            ...
    """
    def decorator(func: Callable) -> Callable:
        manager = RateLimitManager(
            max_retries=max_retries,
            initial_delay=initial_delay,
        )
        
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            return await manager.execute_with_retry(func, *args, **kwargs)
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            return manager.execute_sync_with_retry(func, *args, **kwargs)
        
        # Определяем, асинхронная функция или нет
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    
    return decorator
