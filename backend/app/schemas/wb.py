"""
Pydantic схемы для Wildberries API
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import date, datetime
from decimal import Decimal


class WBAccountCreate(BaseModel):
    """Схема для создания аккаунта WB"""
    api_key: str
    seller_id: Optional[str] = None
    date_from: Optional[date] = None  # Дата начала загрузки статистики


class WBAccountResponse(BaseModel):
    """Схема ответа с аккаунтом WB"""
    id: int
    user_id: int
    seller_id: Optional[str] = None
    is_active: bool
    created_at: datetime
    last_sync_at: Optional[datetime] = None
    is_fully_synced: bool = False
    first_sync_task_id: Optional[int] = None

    class Config:
        from_attributes = True


class SyncRequest(BaseModel):
    """
    Схема legacy-sync запроса (endpoint помечен deprecated).

    Этот endpoint помечен как deprecated и будет удален 2026-09-03.
    Используйте /api/wb/sync/incremental для инкрементной синхронизации.
    """
    date_from: date
    date_to: date
    account_id: Optional[int] = None


class SalesDataResponse(BaseModel):
    """Схема ответа с данными о продажах"""
    id: int
    nm_id: str
    sku: Optional[str] = None
    sale_dt: date
    price: Decimal
    quantity: int
    commission: Decimal
    logistics: Decimal
    delivery_rub: Decimal
    storage_fee: Decimal = Decimal(0)  # Хранение на складе WB
    penalty: Decimal = Decimal(0)  # Штрафы
    acquiring_fee: Decimal = Decimal(0)  # Эквайринг
    advertising: Decimal = Decimal(0)  # Реклама
    cost_price: Optional[Decimal] = None
    profit: Optional[Decimal] = None
    roi: Optional[Decimal] = None
    margin: Optional[Decimal] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    delivery_type: Optional[str] = None  # FBO или FBS

    # Новые поля для классификации
    payment_reason: Optional[str] = None
    document_type: Optional[str] = None
    return_quantity: int = 0
    srid: Optional[str] = None
    supply_number: Optional[str] = None
    for_pay_amount: Decimal = Decimal(0)
    expense_types: Optional[str] = None
    operation_type: Optional[str] = None

    class Config:
        from_attributes = True


class UnitEconomicsResponse(BaseModel):
    """Схема ответа с unit economics данными"""
    sku: Optional[str] = None
    category: Optional[str] = None
    total_sales: Decimal
    total_revenue: Decimal
    total_cost: Decimal
    total_profit: Decimal
    avg_roi: Decimal
    avg_margin: Decimal
    total_expenses: Decimal
    items_count: int


class DashboardSegmentOption(BaseModel):
    """Доступный сегмент исполнения WB для аналитики."""
    code: str
    label: str
    confidence: str = "inferred"


class DashboardSegmentationMetadata(BaseModel):
    """Метаданные о поддержке сегментации dashboard."""
    dimension_key: str = "delivery_type"
    dimension_label: str = "Сегмент исполнения"
    supports_global_segment_filter: bool = False
    support_level: str = "partial"
    available_segments: List[DashboardSegmentOption] = Field(default_factory=list)
    unsupported_kpis: List[str] = Field(default_factory=list)
    requested_segment: Optional[str] = None
    applied_segment: Optional[str] = None
    message: Optional[str] = None


class DashboardKPIs(BaseModel):
    """Схема KPI для дашборда"""
    sales: Decimal
    revenue: Decimal
    cost: Decimal
    expenses: Decimal
    gross_profit: Decimal
    returns: Decimal
    returns_percent: Decimal
    returns_quantity: int = 0  # Количество возвращенных товаров (штук)
    advertising: Decimal = Decimal(0)  # Расходы на рекламу из WBAdvertStats
    ordered: Decimal = Decimal(0)  # Сумма заказов
    ordered_quantity: int = 0  # Количество заказов
    segmentation: Optional[DashboardSegmentationMetadata] = None



class WBCommissionCreate(BaseModel):
    """Схема для создания/обновления комиссии"""
    category_name: str
    category_id: Optional[str] = None
    commission_rate: Decimal
    min_commission: Optional[Decimal] = None
    max_commission: Optional[Decimal] = None
    is_active: bool = True
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None
    notes: Optional[str] = None


class WBCommissionResponse(BaseModel):
    """Схема ответа с комиссией"""
    id: int
    category_name: str
    category_id: Optional[str] = None
    commission_rate: Decimal
    min_commission: Optional[Decimal] = None
    max_commission: Optional[Decimal] = None
    is_active: bool
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CommissionSyncResponse(BaseModel):
    """Схема ответа при синхронизации комиссий"""
    updated_count: int
    message: str


class WBAccountCreateResponse(BaseModel):
    """Схема ответа при создании аккаунта с задачей синхронизации"""
    account: WBAccountResponse
    sync_task_id: int


class SyncTaskResponse(BaseModel):
    """Схема ответа для задачи синхронизации"""
    id: int
    status: str
    progress: int
    message: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    records_imported: int
    total_records: int
    error_message: Optional[str] = None
    status_reason: Optional[str] = None
    retry_in_seconds: Optional[int] = None
    cooldown_until: Optional[datetime] = None


class SalesAnalysisResponse(BaseModel):
    """Схема ответа для анализа данных о продажах"""
    summary: Dict[str, Any]
    operation_types_distribution: Dict[str, Any]
    payment_reason_distribution: Dict[str, Any]
    quantity_distribution: Dict[str, Any]
    price_quantity_combinations: Dict[str, Any]
    expenses_distribution: Dict[str, Any]
    delivery_type_distribution: Dict[str, Any]
    duplication_analysis: Dict[str, Any]
    financial_fields_analysis: Dict[str, Any]
    date_distribution: Dict[str, Any]
    examples_by_category: Dict[str, List[Dict[str, Any]]]
