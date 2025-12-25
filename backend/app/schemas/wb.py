"""
Pydantic схемы для Wildberries API
"""
from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal


class WBAccountCreate(BaseModel):
    """Схема для создания аккаунта WB"""
    api_key: str
    seller_id: Optional[str] = None


class WBAccountResponse(BaseModel):
    """Схема ответа с аккаунтом WB"""
    id: int
    user_id: int
    seller_id: Optional[str] = None
    is_active: bool
    created_at: datetime
    last_sync_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SyncRequest(BaseModel):
    """Схема запроса на синхронизацию"""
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
    items_count: int


class DashboardKPIs(BaseModel):
    """Схема KPI для дашборда"""
    sales: Decimal
    revenue: Decimal
    cost: Decimal
    expenses: Decimal
    gross_profit: Decimal
    net_profit: Decimal
    returns: Decimal
    returns_percent: Decimal
    returns_quantity: int = 0  # Количество возвращенных товаров (штук)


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


class WBAccountCreateResponse(BaseModel):
    """Схема ответа при создании аккаунта с задачей синхронизации"""
    account: WBAccountResponse
    sync_task_id: int
