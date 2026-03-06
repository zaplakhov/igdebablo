"""
Модуль интеграции с Wildberries API

Этот модуль предоставляет единый entry point для взаимодействия с Wildberries API,
реализуя анти-коррупционный слой (Anti-Corruption Layer).

Компоненты:
- WildberriesAdapter: единая точка доступа к WB API
- WBDataMapper: трансформация WB payload в доменную модель
- WBOperationMapper: классификация операций
- WBBatchMapper: пакетная обработка данных

Использование:
    from app.integrations.wildberries import WildberriesAdapter

    async with WildberriesAdapter(api_key) as adapter:
        sales = await adapter.get_sales(date_from, date_to)
"""
from app.integrations.wildberries.adapter import WildberriesAdapter
from app.integrations.wildberries.mapper import WBDataMapper
from app.integrations.wildberries.operation_mapper import WBOperationMapper
from app.integrations.wildberries.batch_mapper import WBBatchMapper
from app.integrations.wildberries.types import (
    WBSalesOperation,
    WBDomainOperation,
    WBAdapterConfig,
)

__all__ = [
    "WildberriesAdapter",
    "WBDataMapper",
    "WBOperationMapper",
    "WBBatchMapper",
    "WBSalesOperation",
    "WBDomainOperation",
    "WBAdapterConfig",
]
