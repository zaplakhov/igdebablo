"""
API роуты для аналитики
"""
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from datetime import date
from typing import List

from app.database import get_db
from app.models.user import User
from app.api.dependencies import get_current_active_user
from app.schemas.analytics import SKUMarginResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter()


@router.get("/sku-margin", response_model=List[SKUMarginResponse])
async def get_sku_margin(
    shop_id: int = Query(..., description="ID магазина"),
    date_from: date = Query(..., description="Дата начала периода"),
    date_to: date = Query(..., description="Дата окончания периода"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Получение аналитики по SKU с расчетом юнит-экономики

    Группирует данные из wb_sales_report по nm_id (артикул) и рассчитывает:
    - Revenue: сумма retail_amount
    - Logistics: сумма delivery_rub
    - Payout: сумма ppvz_for_pay
    - WB Commission: Revenue - Payout - Logistics
    - Items Sold: количество записей где doc_type_name = 'Продажа'
    - Items Returned: количество записей где doc_type_name = 'Возврат'
    """
    try:
        return AnalyticsService.get_sku_margin(
            db, current_user.id, shop_id, date_from, date_to
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )

