"""
Тесты для модуля кэширования
"""

import pytest
import time
from fnmatch import fnmatch
from unittest.mock import patch, MagicMock
from app.utils.cache import (
    get_memory_cached,
    set_memory_cached,
    clear_memory_cache,
    get_multi_level_cached,
    set_multi_level_cached,
    cached,
    invalidate_kpi_cache,
    _make_cache_key,
)


class TestMemoryCache:
    """Тесты для in-memory кэша (L1)"""
    
    def setup_method(self):
        """Очистка кэша перед каждым тестом"""
        clear_memory_cache()
    
    def test_set_and_get(self):
        """Сохранение и получение значения"""
        set_memory_cached("test_key", {"value": 123}, ttl=60)
        result = get_memory_cached("test_key")
        assert result == {"value": 123}
    
    def test_get_nonexistent(self):
        """Получение несуществующего ключа"""
        result = get_memory_cached("nonexistent")
        assert result is None
    
    def test_ttl_expiration(self):
        """Проверка истечения TTL"""
        set_memory_cached("expiring_key", "value", ttl=1)
        
        # Сразу после установки
        assert get_memory_cached("expiring_key") == "value"
        
        # После истечения TTL
        time.sleep(1.1)
        assert get_memory_cached("expiring_key") is None
    
    def test_clear_cache(self):
        """Очистка кэша"""
        set_memory_cached("key1", "value1")
        set_memory_cached("key2", "value2")
        
        clear_memory_cache()
        
        assert get_memory_cached("key1") is None
        assert get_memory_cached("key2") is None


class TestMakeKey:
    """Тесты для создания ключей кэша"""
    
    def test_simple_key(self):
        """Простой ключ"""
        key = _make_cache_key("prefix", "arg1", "arg2")
        assert key == "prefix:arg1:arg2"
    
    def test_key_with_kwargs(self):
        """Ключ с именованными аргументами"""
        key = _make_cache_key("prefix", user_id=1, date="2024-01-01")
        assert "user_id:1" in key
        assert "date:2024-01-01" in key
    
    def test_long_key_hashed(self):
        """Длинный ключ хешируется"""
        long_arg = "x" * 300
        key = _make_cache_key("prefix", long_arg)
        assert "hash:" in key
        assert len(key) < 100

    def test_kpi_invalidation_pattern_matches_sorted_cache_key(self):
        """Паттерн инвалидации KPI должен соответствовать реальному порядку ключей."""
        expected_key = _make_cache_key(
            "kpi_v2",
            user_id=18,
            date_from="2026-04-01",
            date_to="2026-04-30",
            wb_account_id=46,
            delivery_type=None,
        )

        with patch("app.utils.cache.delete_cached") as delete_cached:
            invalidate_kpi_cache(18, 46)

        pattern = delete_cached.call_args.args[0]
        assert fnmatch(expected_key, pattern)


class TestCachedDecorator:
    """Тесты для декоратора @cached"""
    
    def setup_method(self):
        clear_memory_cache()
    
    def test_caches_result(self):
        """Декоратор кэширует результат"""
        call_count = 0
        
        @cached("test", ttl=60, use_multi_level=False)
        def expensive_function(x):
            nonlocal call_count
            call_count += 1
            return x * 2
        
        # Первый вызов - функция выполняется
        with patch('app.utils.cache.get_cached', return_value=None):
            with patch('app.utils.cache.set_cached'):
                result1 = expensive_function(5)
        
        assert result1 == 10
        assert call_count == 1
    
    def test_returns_cached_value(self):
        """Декоратор возвращает кэшированное значение"""
        @cached("test", ttl=60, use_multi_level=False)
        def expensive_function(x):
            return x * 2
        
        # Мокаем кэш с готовым значением
        with patch('app.utils.cache.get_cached', return_value=100):
            result = expensive_function(5)
        
        assert result == 100  # Кэшированное значение, не 10


class TestMultiLevelCache:
    """Тесты для многоуровневого кэша"""
    
    def setup_method(self):
        clear_memory_cache()
    
    def test_l1_hit(self):
        """Попадание в L1 кэш"""
        set_memory_cached("ml_key", "l1_value")
        
        result = get_multi_level_cached("ml_key")
        assert result == "l1_value"
    
    def test_l2_promotes_to_l1(self):
        """Значение из L2 копируется в L1"""
        # L1 пуст, L2 имеет значение
        with patch('app.utils.cache.get_cached', return_value="l2_value"):
            result = get_multi_level_cached("promote_key")
        
        assert result == "l2_value"
        # Проверяем, что значение теперь в L1
        assert get_memory_cached("promote_key") == "l2_value"
    
    def test_set_saves_to_both_levels(self):
        """Сохранение в оба уровня"""
        with patch('app.utils.cache.set_cached', return_value=True) as mock_redis:
            set_multi_level_cached("both_key", "both_value", ttl=300)
        
        # L1 должен иметь значение
        assert get_memory_cached("both_key") == "both_value"
        # Redis должен быть вызван
        mock_redis.assert_called_once()
