"""
Типы данных для интеграции с Wildberries
"""
from dataclasses import dataclass
from decimal import Decimal
from datetime import datetime
from typing import Optional, Dict, Any


@dataclass
class WBSalesOperation:
    """
    Сырые данные операции продаж из Wildberries API

    Это структура, соответствующая финансовым строкам WB Finance API
    /api/finance/v1/sales-reports/detailed.
    """

    # Идентификаторы
    nm_id: str
    supplier_article: str
    odid: str  # Уникальный ID транзакции (srid)

    # Дата и количество
    sale_dt: datetime
    quantity: int

    # Цены
    retail_price: Decimal
    for_pay_amount: Decimal  # Сумма к выплате продавцу

    # Расходы
    commission: Decimal
    delivery_rub: Decimal
    storage_fee: Decimal
    penalty: Decimal
    acquiring_fee: Decimal
    supplier_promo: Decimal
    cashback_commission_change: Decimal

    # Поля классификации
    payment_reason: str
    document_type: str
    return_quantity: int

    # Метаданные
    category: str
    brand: str
    sale_type: Optional[int]
    warehouse_name: Optional[str]
    supply_number: str

    # Сырые данные для отладки
    raw_data: Dict[str, Any]


@dataclass
class WBDomainOperation:
    """
    Доменная модель операции после маппинга

    Это структура, используемая внутри приложения
    """

    # Идентификаторы
    nm_id: str
    sku: str
    srid: str

    # Дата и количество
    sale_dt: datetime
    quantity: int

    # Цены
    price: Decimal
    for_pay_amount: Decimal

    # Расходы (полные)
    commission: Decimal
    logistics: Decimal
    storage_fee: Decimal
    penalty: Decimal
    acquiring_fee: Decimal
    advertising: Decimal
    cashback_commission_change: Decimal

    # Классификация
    operation_type: str
    payment_reason: str
    document_type: str
    return_quantity: int
    expense_types: str

    # Метаданные
    category: str
    brand: str
    delivery_type: str
    sale_type: Optional[int]
    warehouse_name: Optional[str]
    supply_number: str

    # Расширенные данные
    cost_price: Optional[Decimal] = None
    profit: Optional[Decimal] = None
    roi: Optional[Decimal] = None
    margin: Optional[Decimal] = None


@dataclass
class WBAdapterConfig:
    """Конфигурация адаптера"""

    # Retry настройки
    max_retries: int = 3
    base_delay: float = 1.0
    max_delay: float = 10.0

    # Rate limiting
    enable_rate_limiting: bool = True
    requests_per_minute: int = 60

    # Observability
    enable_metrics: bool = True
    enable_tracing: bool = False

    # Флаги фич
    use_v5_api: bool = True
    enable_fallback_to_v1: bool = True
