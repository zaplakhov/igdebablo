"""
Утилиты для кэширования данных в Redis
"""
import json
import hashlib
from typing import Optional, Any
import redis
from app.config import settings
import logging

logger = logging.getLogger(__name__)

# Глобальный клиент Redis для кэширования (синхронный)
_cache_client: Optional[redis.Redis] = None


def get_cache_client() -> Optional[redis.Redis]:
    """Получение клиента Redis для кэширования (синхронный)"""
    global _cache_client
    if _cache_client is None:
        try:
            _cache_client = redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True
            )
            # Проверяем подключение
            _cache_client.ping()
            logger.info("Redis кэш клиент инициализирован")
        except Exception as e:
            logger.warning(f"Ошибка инициализации Redis кэша: {e}. Кэширование отключено.")
            return None
    return _cache_client


def close_cache_client():
    """Закрытие соединения с Redis"""
    global _cache_client
    if _cache_client:
        _cache_client.close()
        _cache_client = None


def _make_cache_key(prefix: str, *args, **kwargs) -> str:
    """Создание ключа кэша из префикса и параметров"""
    # Создаем строку из всех аргументов
    key_parts = [prefix]
    if args:
        key_parts.extend(str(arg) for arg in args)
    if kwargs:
        # Сортируем kwargs для консистентности
        sorted_kwargs = sorted(kwargs.items())
        key_parts.extend(f"{k}:{v}" for k, v in sorted_kwargs)
    
    key_string = ":".join(key_parts)
    # Хэшируем длинные ключи
    if len(key_string) > 200:
        key_hash = hashlib.md5(key_string.encode()).hexdigest()
        return f"{prefix}:hash:{key_hash}"
    return key_string


def get_cached(key: str) -> Optional[Any]:
    """Получение значения из кэша"""
    try:
        client = get_cache_client()
        if client is None:
            return None
        
        value = client.get(key)
        if value is None:
            return None
        
        # Пытаемся распарсить JSON
        try:
            parsed = json.loads(value)
            # Конвертируем Decimal строки обратно в Decimal для словарей
            if isinstance(parsed, dict):
                return _convert_decimal_strings(parsed)
            return parsed
        except (json.JSONDecodeError, TypeError):
            # Если не JSON, возвращаем как строку
            return value
    except Exception as e:
        logger.warning(f"Ошибка получения из кэша {key}: {e}")
        return None


def set_cached(key: str, value: Any, ttl: int = 300) -> bool:
    """Сохранение значения в кэш с TTL (в секундах)"""
    try:
        client = get_cache_client()
        if client is None:
            return False
        
        # Сериализуем значение в JSON
        if isinstance(value, (dict, list)):
            serialized = json.dumps(value, default=str)
        else:
            serialized = str(value)
        
        client.setex(key, ttl, serialized)
        return True
    except Exception as e:
        logger.warning(f"Ошибка сохранения в кэш {key}: {e}")
        return False


def _convert_decimal_strings(data: dict) -> dict:
    """Конвертирует строковые представления Decimal обратно в Decimal"""
    from decimal import Decimal
    result = {}
    for key, value in data.items():
        if isinstance(value, str):
            # Пытаемся распарсить как Decimal
            try:
                if '.' in value or value.isdigit() or (value.startswith('-') and value[1:].isdigit()):
                    result[key] = Decimal(value)
                else:
                    result[key] = value
            except:
                result[key] = value
        elif isinstance(value, dict):
            result[key] = _convert_decimal_strings(value)
        elif isinstance(value, list):
            result[key] = [_convert_decimal_strings(item) if isinstance(item, dict) else item for item in value]
        else:
            result[key] = value
    return result


def delete_cached(key_pattern: str) -> int:
    """Удаление ключей по паттерну (использует SCAN для производительности)"""
    try:
        client = get_cache_client()
        if client is None:
            return 0
        
        # Используем SCAN вместо keys() для лучшей производительности на больших БД
        # SCAN не блокирует Redis и работает итеративно
        keys_to_delete = []
        cursor = 0
        while True:
            cursor, keys = client.scan(cursor, match=key_pattern, count=100)
            keys_to_delete.extend(keys)
            if cursor == 0:
                break
        
        if keys_to_delete:
            return client.delete(*keys_to_delete)
        return 0
    except Exception as e:
        logger.warning(f"Ошибка удаления кэша {key_pattern}: {e}")
        return 0


def cache_kpi(
    user_id: int,
    date_from: str,
    date_to: str,
    wb_account_id: Optional[int],
    delivery_type: Optional[str],
    kpi_data: dict,
    ttl: int = 600  # 10 минут по умолчанию
) -> bool:
    """Кэширование KPI данных для дашборда"""
    cache_key = _make_cache_key(
        "kpi_v2",
        user_id=user_id,
        date_from=date_from,
        date_to=date_to,
        wb_account_id=wb_account_id,
        delivery_type=delivery_type
    )
    return set_cached(cache_key, kpi_data, ttl)


def get_cached_kpi(
    user_id: int,
    date_from: str,
    date_to: str,
    wb_account_id: Optional[int],
    delivery_type: Optional[str]
) -> Optional[dict]:
    """Получение KPI данных из кэша"""
    cache_key = _make_cache_key(
        "kpi_v2",
        user_id=user_id,
        date_from=date_from,
        date_to=date_to,
        wb_account_id=wb_account_id,
        delivery_type=delivery_type
    )
    return get_cached(cache_key)



def invalidate_kpi_cache(user_id: int, wb_account_id: Optional[int] = None):
    """Инвалидация кэша KPI для пользователя"""
    if wb_account_id:
        pattern = f"kpi_v2:user_id:{user_id}:wb_account_id:{wb_account_id}:*"
    else:
        pattern = f"kpi_v2:user_id:{user_id}:*"
    delete_cached(pattern)


# ============== Многоуровневое кэширование ==============

# In-memory cache для горячих данных (L1)
_memory_cache: dict = {}
_memory_cache_ttl: dict = {}

import time
from functools import wraps


def get_memory_cached(key: str) -> Optional[Any]:
    """Получение из in-memory кэша (L1)"""
    if key in _memory_cache:
        # Проверяем TTL
        if key in _memory_cache_ttl:
            if time.time() > _memory_cache_ttl[key]:
                # Истёк срок
                del _memory_cache[key]
                del _memory_cache_ttl[key]
                return None
        return _memory_cache[key]
    return None


def set_memory_cached(key: str, value: Any, ttl: int = 60) -> bool:
    """Сохранение в in-memory кэш (L1)"""
    _memory_cache[key] = value
    _memory_cache_ttl[key] = time.time() + ttl
    
    # Ограничиваем размер кэша
    if len(_memory_cache) > 1000:
        # Удаляем старые записи
        oldest_key = min(_memory_cache_ttl, key=_memory_cache_ttl.get)
        del _memory_cache[oldest_key]
        del _memory_cache_ttl[oldest_key]
    
    return True


def clear_memory_cache():
    """Очистка in-memory кэша"""
    global _memory_cache, _memory_cache_ttl
    _memory_cache = {}
    _memory_cache_ttl = {}


def get_multi_level_cached(key: str) -> Optional[Any]:
    """
    Многоуровневое получение из кэша
    
    L1: In-memory (быстро, но ограничено)
    L2: Redis (медленнее, но распределённо)
    """
    # L1 - Memory
    value = get_memory_cached(key)
    if value is not None:
        return value
    
    # L2 - Redis
    value = get_cached(key)
    if value is not None:
        # Сохраняем в L1 для быстрого доступа
        set_memory_cached(key, value, ttl=30)  # Короткий TTL для L1
        return value
    
    return None


def set_multi_level_cached(key: str, value: Any, ttl: int = 300) -> bool:
    """
    Многоуровневое сохранение в кэш
    
    Сохраняет в оба уровня с разными TTL
    """
    # L1 - Memory (короткий TTL)
    set_memory_cached(key, value, ttl=min(60, ttl))
    
    # L2 - Redis (полный TTL)
    return set_cached(key, value, ttl)


def cached(prefix: str, ttl: int = 300, use_multi_level: bool = True):
    """
    Декоратор для кэширования результатов функции
    
    Пример использования:
        @cached("user_stats", ttl=600)
        def get_user_stats(user_id: int) -> dict:
            ...
    
    Args:
        prefix: Префикс для ключа кэша
        ttl: Время жизни кэша в секундах
        use_multi_level: Использовать многоуровневый кэш
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Создаём ключ кэша
            cache_key = _make_cache_key(prefix, *args, **kwargs)
            
            # Пытаемся получить из кэша
            if use_multi_level:
                cached_value = get_multi_level_cached(cache_key)
            else:
                cached_value = get_cached(cache_key)
            
            if cached_value is not None:
                return cached_value
            
            # Выполняем функцию
            result = func(*args, **kwargs)
            
            # Сохраняем в кэш
            if result is not None:
                if use_multi_level:
                    set_multi_level_cached(cache_key, result, ttl)
                else:
                    set_cached(cache_key, result, ttl)
            
            return result
        
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Создаём ключ кэша
            cache_key = _make_cache_key(prefix, *args, **kwargs)
            
            # Пытаемся получить из кэша
            if use_multi_level:
                cached_value = get_multi_level_cached(cache_key)
            else:
                cached_value = get_cached(cache_key)
            
            if cached_value is not None:
                return cached_value
            
            # Выполняем функцию
            result = await func(*args, **kwargs)
            
            # Сохраняем в кэш
            if result is not None:
                if use_multi_level:
                    set_multi_level_cached(cache_key, result, ttl)
                else:
                    set_cached(cache_key, result, ttl)
            
            return result
        
        # Определяем, асинхронная функция или нет
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return wrapper
    
    return decorator


def get_cache_stats() -> dict:
    """Получение статистики кэша"""
    stats = {
        "memory_cache_size": len(_memory_cache),
        "memory_cache_keys": list(_memory_cache.keys())[:10],  # Первые 10 ключей
    }
    
    try:
        client = get_cache_client()
        if client:
            info = client.info("memory")
            stats["redis_memory_used"] = info.get("used_memory_human", "unknown")
            stats["redis_connected"] = True
        else:
            stats["redis_connected"] = False
    except Exception as e:
        stats["redis_connected"] = False
        stats["redis_error"] = str(e)
    
    return stats
