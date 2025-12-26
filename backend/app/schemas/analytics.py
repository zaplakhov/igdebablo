"""
Схемы для аналитических endpoints
"""
from pydantic import BaseModel
from typing import Optional
from decimal import Decimal
from datetime import date


class SKUMarginResponse(BaseModel):
    """Ответ для endpoint /analytics/sku-margin"""
    nm_id: str  # Артикул WB
    sa_name: Optional[str] = None  # Vendor code
    revenue: Decimal  # SUM(retail_amount)
    logistics: Decimal  # SUM(delivery_rub)
    payout: Decimal  # SUM(ppvz_for_pay)
    wb_commission: Decimal  # Revenue - Payout - Logistics
    items_sold: int  # COUNT где doc_type_name = 'Продажа'
    items_returned: int  # COUNT где doc_type_name = 'Возврат'
    
    class Config:
        from_attributes = True




