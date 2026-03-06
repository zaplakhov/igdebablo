"""
Батч-маппер для пакетной обработки данных Wildberries

Этот модуль обеспечивает пакетное преобразование сырых данных в доменную модель.
"""
import logging
from typing import Dict, List

from app.integrations.wildberries.types import WBSalesOperation, WBDomainOperation
from app.integrations.wildberries.exceptions import WBDataMappingError
from app.integrations.wildberries.mapper import WBDataMapper
from app.integrations.wildberries.operation_mapper import WBOperationMapper

logger = logging.getLogger(__name__)


class WBBatchMapper:
    """
    Батч-маппер для пакетной обработки данных Wildberries

    Обеспечивает пакетное преобразование сырых данных в доменную модель
    с обработкой ошибок и логированием.
    """

    @staticmethod
    def batch_to_domain(
        operations: List[Dict],
        cost_prices: Dict[str, float] = None
    ) -> List[WBDomainOperation]:
        """
        Пакетное преобразование сырых данных в доменную модель

        Args:
            operations: Список сырых данных из WB API
            cost_prices: Словарь себестоимостей {sku: cost_price}

        Returns:
            Список доменных моделей
        """
        if cost_prices is None:
            cost_prices = {}

        result = []
        for idx, raw_data in enumerate(operations):
            try:
                # Маппинг в структурированный формат
                sales_op = WBDataMapper.map_sales_operation(raw_data)

                # Поиск себестоимости
                cost_price = None
                sku = sales_op.supplier_article
                nm_id = sales_op.nm_id

                if sku and sku in cost_prices:
                    cost_price = cost_prices[sku]
                elif nm_id and nm_id in cost_prices:
                    cost_price = cost_prices[nm_id]

                # Преобразование в доменную модель
                domain_op = WBDataMapper.to_domain(sales_op, cost_price)
                result.append(domain_op)

            except WBDataMappingError as e:
                logger.warning(
                    f"Ошибка маппинга записи {idx}: {e}, данные пропущены"
                )
                continue

        return result
