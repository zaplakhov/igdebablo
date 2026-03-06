"""
Сервис для распределенной блокировки с использованием Redis

Предоставляет механизмы для:
1. Получения блокировки с TTL
2. Освобождения блокировки
3. Контекст-менеджер для безопасного использования блокировки
"""
from contextlib import contextmanager
from typing import Optional, Callable
import time
import logging

logger = logging.getLogger(__name__)


class DistributedLock:
    """
    Распределенная блокировка на основе Redis

    Использует Redis SET с параметром NX (создать только если не существует)
    и TTL для автоматического освобождения при сбое.
    """

    # Префикс для ключей блокировки в Redis
    LOCK_KEY_PREFIX = "lock:sync:"

    # Время жизни блокировки по умолчанию (30 минут)
    DEFAULT_TTL = 1800  # 30 минут в секундах

    # Интервал между попытками получения блокировки (по умолчанию 1 секунда)
    DEFAULT_RETRY_DELAY = 1

    # Максимальное время ожидания блокировки (по умолчанию 10 минут)
    DEFAULT_TIMEOUT = 600  # 10 минут в секундах

    def __init__(self, redis_client):
        """
        Инициализация distributed lock

        Args:
            redis_client: Клиент Redis (redis.Redis или совместимый)
        """
        self.redis = redis_client

    def acquire(
        self,
        lock_key: str,
        ttl: int = None,
        timeout: int = None,
        retry_delay: int = None
    ) -> Optional[str]:
        """
        Получение блокировки

        Args:
            lock_key: Уникальный ключ блокировки
            ttl: Время жизни блокировки в секундах (по умолчанию DEFAULT_TTL)
            timeout: Максимальное время ожидания в секундах (по умолчанию DEFAULT_TIMEOUT)
            retry_delay: Интервал между попытками в секундах (по умолчанию DEFAULT_RETRY_DELAY)

        Returns:
            Значение токена блокировки или None если не удалось получить
        """
        if not self.redis:
            logger.warning("Redis клиент не доступен, блокировка не будет использована")
            return None

        ttl = ttl or self.DEFAULT_TTL
        timeout = timeout or self.DEFAULT_TIMEOUT
        retry_delay = retry_delay or self.DEFAULT_RETRY_DELAY

        # Формируем полный ключ в Redis
        full_key = f"{self.LOCK_KEY_PREFIX}{lock_key}"

        # Генерируем уникальный токен для этой блокировки
        # Используем случайный UUID для безопасности
        import uuid
        token = str(uuid.uuid4())

        start_time = time.time()
        elapsed = 0

        logger.info(
            f"DistributedLock: попытка получить блокировку "
            f"(key={full_key[:50]}..., ttl={ttl}s, timeout={timeout}s)"
        )

        while elapsed < timeout:
            # Пытаемся установить блокировку с NX (создать только если не существует)
            acquired = self.redis.set(
                name=full_key,
                value=token,
                nx=True,
                ex=ttl
            )

            if acquired:
                logger.info(
                    f"DistributedLock: блокировка получена "
                    f"(key={full_key[:50]}..., token={token[:20]}...)"
                )
                return token

            # Блокировка занята, ждем
            time.sleep(retry_delay)
            elapsed = time.time() - start_time

        # Не удалось получить блокировку за отведенное время
        logger.warning(
            f"DistributedLock: не удалось получить блокировку за {timeout}s "
            f"(key={full_key[:50]}...)"
        )
        return None

    def release(self, lock_key: str, token: str) -> bool:
        """
        Освобождение блокировки

        Использует Lua скрипт для атомарной проверки и удаления
        (только если токен совпадает).

        Args:
            lock_key: Уникальный ключ блокировки
            token: Токен блокировки, полученный при acquire

        Returns:
            True если блокировка была освобождена, False иначе
        """
        if not self.redis:
            logger.warning("Redis клиент не доступен, невозможно освободить блокировку")
            return False

        full_key = f"{self.LOCK_KEY_PREFIX}{lock_key}"

        # Lua скрипт для атомарной проверки и удаления
        # Проверяем, что значение равно токену, и удаляем только в этом случае
        lua_script = """
        if redis.call("get", KEYS[1]) == ARGV[1] then
            return redis.call("del", KEYS[1])
        else
            return 0
        end
        """

        result = self.redis.eval(
            lua_script, 1, full_key, token
        )

        if result > 0:
            logger.info(
                f"DistributedLock: блокировка освобождена "
                f"(key={full_key[:50]}..., token={token[:20]}...)"
            )
            return True
        else:
            logger.warning(
                f"DistributedLock: не удалось освободить блокировку "
                f"(возможно истекла или принадлежит другому процессу) "
                f"(key={full_key[:50]}...)"
            )
            return False

    def extend(self, lock_key: str, token: str, additional_ttl: int = None) -> bool:
        """
        Продление времени жизни блокировки

        Args:
            lock_key: Уникальный ключ блокировки
            token: Токен блокировки, полученный при acquire
            additional_ttl: Дополнительное время в секундах (по умолчанию DEFAULT_TTL)

        Returns:
            True если блокировка была продлена, False иначе
        """
        if not self.redis:
            logger.warning("Redis клиент не доступен, невозможно продлить блокировку")
            return False

        full_key = f"{self.LOCK_KEY_PREFIX}{lock_key}"
        additional_ttl = additional_ttl or self.DEFAULT_TTL

        # Lua скрипт для атомарного продления
        # Проверяем токен и продлеваем только если он совпадает
        lua_script = """
        if redis.call("get", KEYS[1]) == ARGV[1] then
            return redis.call("expire", KEYS[1], ARGV[2])
        else
            return 0
        end
        """

        result = self.redis.eval(
            lua_script, 1, full_key, token, additional_ttl
        )

        if result > 0:
            logger.info(
                f"DistributedLock: блокировка продлена на {additional_ttl}s "
                f"(key={full_key[:50]}..., token={token[:20]}...)"
            )
            return True
        else:
            logger.warning(
                f"DistributedLock: не удалось продлить блокировку "
                f"(возможно истекла или принадлежит другому процессу) "
                f"(key={full_key[:50]}...)"
            )
            return False

    def is_locked(self, lock_key: str) -> bool:
        """
        Проверка, заблокирован ли ресурс

        Args:
            lock_key: Уникальный ключ блокировки

        Returns:
            True если заблокирован, False иначе
        """
        if not self.redis:
            return False

        full_key = f"{self.LOCK_KEY_PREFIX}{lock_key}"
        return self.redis.exists(full_key) > 0

    def get_ttl(self, lock_key: str) -> Optional[int]:
        """
        Получение времени до истечения блокировки

        Args:
            lock_key: Уникальный ключ блокировки

        Returns:
            Время до истечения в секундах или None если блокировка не существует
        """
        if not self.redis:
            return None

        full_key = f"{self.LOCK_KEY_PREFIX}{lock_key}"
        return self.redis.ttl(full_key)

    @contextmanager
    def lock_context(
        self,
        lock_key: str,
        ttl: int = None,
        timeout: int = None,
        retry_delay: int = None
    ):
        """
        Контекст-менеджер для безопасного использования блокировки

        Usage:
            with distributed_lock.lock_context("sync:account:123"):
                # Код, который должен выполняться атомарно
                pass

        Args:
            lock_key: Уникальный ключ блокировки
            ttl: Время жизни блокировки в секундах
            timeout: Максимальное время ожидания в секундах
            retry_delay: Интервал между попытками в секундах
        """
        token = None
        try:
            token = self.acquire(
                lock_key=lock_key,
                ttl=ttl,
                timeout=timeout,
                retry_delay=retry_delay
            )

            if token is None:
                raise RuntimeError(
                    f"Не удалось получить блокировку для {lock_key} "
                    f"за {timeout or self.DEFAULT_TIMEOUT} секунд"
                )

            yield token

        finally:
            if token:
                self.release(lock_key, token)


class DistributedLockError(Exception):
    """Исключение для ошибок distributed lock"""
    pass


def get_distributed_lock(redis_client) -> DistributedLock:
    """
    Фабрика для создания DistributedLock

    Args:
        redis_client: Клиент Redis

    Returns:
        Экземпляр DistributedLock
    """
    return DistributedLock(redis_client)
