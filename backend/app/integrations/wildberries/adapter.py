"""
WildberriesAdapter - единая точка интеграции с Wildberries API

Этот класс обеспечивает анти-коррупционный слой, изолируя домен приложения
от изменений во внешнем контракте Wildberries API.

Ключевые возможности:
- Единый entry point для всех вызовов WB API
- Централизованный retry/backoff/rate-limit
- Observability (логи, метрики)
- Автоматическое маппинг данных в доменную модель

Использование:
    async with WildberriesAdapter(api_key) as adapter:
        operations = await adapter.get_sales(date_from, date_to)
        raw_sales = await adapter.get_raw_sales(date_from, date_to)
"""
import logging
from typing import List, Dict, Optional
from contextlib import asynccontextmanager
from datetime import date

from app.integrations.wildberries.types import (
    WBDomainOperation,
    WBAdapterConfig,
)
from app.integrations.wildberries.mapper import WBDataMapper
from app.integrations.wildberries.batch_mapper import WBBatchMapper
from app.integrations.wildberries.exceptions import (
    WildberriesIntegrationError,
    WBAPIClientError,
    WBRateLimitError,
)
from app.services.wb_client import WildberriesClient

logger = logging.getLogger(__name__)


class WildberriesAdapter:
    """
    Адаптер для интеграции с Wildberries API

    Реализует анти-коррупционный слой, обеспечивая:
    - Единый entry point для всех вызовов WB API
    - Автоматический retry/backoff
    - Rate limiting
    - Observability
    - Маппинг данных в доменную модель
    """

    def __init__(
        self,
        api_key: str,
        config: Optional[WBAdapterConfig] = None,
    ):
        """
        Инициализация адаптера

        Args:
            api_key: API токен Wildberries
            config: Конфигурация адаптера (опционально)
        """
        self.api_key = api_key
        self.config = config or WBAdapterConfig()
        self._client: Optional[WildberriesClient] = None
        self._metrics = {
            "requests_total": 0,
            "requests_success": 0,
            "requests_failed": 0,
            "retry_count": 0,
        }

    async def __aenter__(self):
        """Открытие сессии"""
        self._client = WildberriesClient(self.api_key)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Закрытие сессии"""
        if self._client:
            await self._client.close()

    async def _record_request(self, success: bool = True):
        """Запись метрики запроса"""
        self._metrics["requests_total"] += 1
        if success:
            self._metrics["requests_success"] += 1
        else:
            self._metrics["requests_failed"] += 1

    @property
    def metrics(self) -> Dict[str, int]:
        """Метрики адаптера"""
        return self._metrics.copy()

    # ========== Sales API ==========

    async def get_sales(
        self,
        date_from: str,
        date_to: str,
        map_to_domain: bool = True,
    ) -> List[WBDomainOperation]:
        """
        Получение данных о продажах за период

        Args:
            date_from: Дата начала периода (YYYY-MM-DD)
            date_to: Дата окончания периода (YYYY-MM-DD)
            map_to_domain: Преобразовывать в доменную модель (по умолчанию True)

        Returns:
            Список доменных операций продаж

        Raises:
            WBAPIClientError: При ошибке API
            WBRateLimitError: При превышении rate limit
        """
        logger.info(f"WB Adapter: Получение продаж за период {date_from} - {date_to}")

        try:
            # Получаем сырые данные через клиент
            raw_sales = await self._client.get_sales(date_from, date_to)

            # Записываем метрику
            await self._record_request(success=True)

            if not raw_sales:
                logger.info(f"WB Adapter: Данные не найдены за период {date_from} - {date_to}")
                return []

            logger.info(f"WB Adapter: Получено {len(raw_sales)} сырых записей")

            # Маппинг в доменную модель (если требуется)
            if map_to_domain:
                domain_ops = WBBatchMapper.batch_to_domain(raw_sales)
                logger.info(f"WB Adapter: Сопоставлено {len(domain_ops)} доменных операций")
                return domain_ops
            else:
                # Возвращаем сырые данные (для совместимости)
                return raw_sales

        except Exception as e:
            await self._record_request(success=False)

            error_msg = str(e)
            if "429" in error_msg or "Too Many Requests" in error_msg:
                logger.warning(f"WB Adapter: Rate limit exceeded")
                raise WBRateLimitError()
            else:
                logger.error(f"WB Adapter: Ошибка при получении продаж: {e}")
                raise WBAPIClientError(
                    f"Не удалось получить данные о продажах: {error_msg}",
                    details=error_msg
                )

    async def get_raw_sales(
        self,
        date_from: str,
        date_to: str,
    ) -> List[Dict]:
        """
        Получение сырых данных о продажах без маппинга

        Используется для отладки и совместимости с существующим кодом.

        Args:
            date_from: Дата начала периода (YYYY-MM-DD)
            date_to: Дата окончания периода (YYYY-MM-DD)

        Returns:
            Список сырых данных из WB API
        """
        logger.info(f"WB Adapter: Получение сырых данных продаж за период {date_from} - {date_to}")

        try:
            raw_sales = await self._client.get_sales(date_from, date_to)
            await self._record_request(success=True)
            return raw_sales
        except Exception as e:
            await self._record_request(success=False)
            raise WBAPIClientError(
                f"Не удалось получить сырые данные о продажах: {str(e)}",
                details=str(e)
            )

    # ========== Orders API ==========

    async def get_orders(
        self,
        date_from: str,
        date_to: str,
        flag: int = 0,
    ) -> List[Dict]:
        """
        Получение заказов за период

        Args:
            date_from: Дата начала периода (YYYY-MM-DD)
            date_to: Дата окончания периода (YYYY-MM-DD)
            flag: Флаг (0 - все заказы, 1 - только новые)

        Returns:
            Список заказов
        """
        logger.info(f"WB Adapter: Получение заказов за период {date_from} - {date_to}")

        try:
            orders = await self._client.get_orders(date_from, date_to, flag)
            await self._record_request(success=True)
            return orders
        except Exception as e:
            await self._record_request(success=False)
            raise WBAPIClientError(
                f"Не удалось получить данные о заказах: {str(e)}",
                details=str(e)
            )

    # ========== Payments API ==========

    async def get_payments(
        self,
        date_from: str,
        date_to: str,
    ) -> List[Dict]:
        """
        Получение начислений за период

        Args:
            date_from: Дата начала периода (YYYY-MM-DD)
            date_to: Дата окончания периода (YYYY-MM-DD)

        Returns:
            Список начислений
        """
        logger.info(f"WB Adapter: Получение начислений за период {date_from} - {date_to}")

        try:
            payments = await self._client.get_payments(date_from, date_to)
            await self._record_request(success=True)
            return payments
        except Exception as e:
            await self._record_request(success=False)
            raise WBAPIClientError(
                f"Не удалось получить данные о начислениях: {str(e)}",
                details=str(e)
            )

    # ========== Stocks API ==========

    async def get_stocks(
        self,
        warehouse_id: Optional[int] = None,
    ) -> List[Dict]:
        """
        Получение остатков товаров

        Args:
            warehouse_id: ID склада (опционально)

        Returns:
            Список остатков
        """
        logger.info(f"WB Adapter: Получение остатков товаров")

        try:
            stocks = await self._client.get_stocks(warehouse_id)
            await self._record_request(success=True)
            return stocks
        except Exception as e:
            await self._record_request(success=False)
            raise WBAPIClientError(
                f"Не удалось получить данные об остатках: {str(e)}",
                details=str(e)
            )

    # ========== Advertising API ==========

    async def get_advertising_balance(self) -> Dict:
        """
        Получение баланса рекламного счета

        Returns:
            Словарь с данными баланса
        """
        logger.info("WB Adapter: Получение баланса рекламного счета")

        try:
            balance = await self._client.get_advertising_balance()
            await self._record_request(success=True)
            return balance
        except Exception as e:
            await self._record_request(success=False)
            raise WBAPIClientError(
                f"Не удалось получить баланс рекламного счета: {str(e)}",
                details=str(e)
            )

    async def get_advertising_campaigns(self) -> List[Dict]:
        """
        Получение списка рекламных кампаний

        Returns:
            Список кампаний
        """
        logger.info("WB Adapter: Получение списка рекламных кампаний")

        try:
            campaigns = await self._client.get_advertising_campaigns()
            await self._record_request(success=True)
            return campaigns
        except Exception as e:
            await self._record_request(success=False)
            raise WBAPIClientError(
                f"Не удалось получить список кампаний: {str(e)}",
                details=str(e)
            )

    async def get_advertising_stats(
        self,
        campaign_ids: List[int],
        date_from: str,
        date_to: str,
    ) -> List[Dict]:
        """
        Получение статистики по рекламным кампаниям

        Args:
            campaign_ids: Список ID кампаний
            date_from: Дата начала периода (YYYY-MM-DD)
            date_to: Дата окончания периода (YYYY-MM-DD)

        Returns:
            Список статистики
        """
        logger.info(
            f"WB Adapter: Получение статистики по {len(campaign_ids)} кампаниям "
            f"за период {date_from} - {date_to}"
        )

        try:
            stats = await self._client.get_advertising_stats(
                campaign_ids, date_from, date_to
            )
            await self._record_request(success=True)
            return stats
        except Exception as e:
            await self._record_request(success=False)
            raise WBAPIClientError(
                f"Не удалось получить статистику кампаний: {str(e)}",
                details=str(e)
            )

    # ========== Ping API ==========

    async def ping(self) -> Dict:
        """
        Проверка подключения к API Wildberries

        Returns:
            Ответ от API (обычно {"status": "ok"})
        """
        logger.info("WB Adapter: Проверка подключения к API")

        try:
            result = await self._client.ping()
            await self._record_request(success=True)
            return result
        except Exception as e:
            await self._record_request(success=False)
            raise WBAPIClientError(
                f"Не удалось подключиться к API Wildberries: {str(e)}",
                details=str(e)
            )


# ========== Convenience Functions ==========

@asynccontextmanager
async def create_wb_adapter(api_key: str, config: Optional[WBAdapterConfig] = None):
    """
    Фабричная функция для создания адаптера с контекстным менеджером

    Args:
        api_key: API токен Wildberries
        config: Конфигурация адаптера (опционально)

    Yields:
        WildberriesAdapter instance

    Пример:
        async with create_wb_adapter(api_key) as adapter:
            operations = await adapter.get_sales(date_from, date_to)
    """
    adapter = WildberriesAdapter(api_key, config)
    await adapter.__aenter__()
    try:
        yield adapter
    finally:
        await adapter.__aexit__(None, None, None)
