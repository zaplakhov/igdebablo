"""
API роуты для аналитики
"""
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from datetime import date
from typing import List, Optional
from decimal import Decimal

from app.database import get_db
from app.models.user import User
from app.models.shop import Shop
from app.models.wb_sales_report import WBSalesReport
from app.api.dependencies import get_current_active_user
from app.schemas.analytics import SKUMarginResponse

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
    # Проверяем, что магазин принадлежит пользователю
    shop = db.query(Shop).filter(
        Shop.id == shop_id,
        Shop.user_id == current_user.id
    ).first()
    
    if not shop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Магазин не найден или не принадлежит пользователю"
        )
    
    # SQL-запрос с группировкой по nm_id
    query = db.query(
        WBSalesReport.nm_id,
        func.max(WBSalesReport.sa_name).label('sa_name'),
        func.sum(WBSalesReport.retail_amount).label('revenue'),
        func.sum(WBSalesReport.delivery_rub).label('logistics'),
        func.sum(WBSalesReport.ppvz_for_pay).label('payout'),
        func.sum(
            case(
                (WBSalesReport.doc_type_name == 'Продажа', 1),
                else_=0
            )
        ).label('items_sold'),
        func.sum(
            case(
                (WBSalesReport.doc_type_name == 'Возврат', 1),
                else_=0
            )
        ).label('items_returned'),
    ).filter(
        WBSalesReport.shop_id == shop_id,
        WBSalesReport.date_from <= date_to,
        WBSalesReport.date_to >= date_from
    ).group_by(
        WBSalesReport.nm_id
    )
    
    results = query.all()
    
    # Преобразуем результаты в формат ответа
    response_data = []
    for row in results:
        revenue = Decimal(str(row.revenue or 0))
        logistics = Decimal(str(row.logistics or 0))
        payout = Decimal(str(row.payout or 0))
        wb_commission = revenue - payout - logistics
        
        response_data.append(SKUMarginResponse(
            nm_id=str(row.nm_id),
            sa_name=row.sa_name,
            revenue=revenue,
            logistics=logistics,
            payout=payout,
            wb_commission=wb_commission,
            items_sold=int(row.items_sold or 0),
            items_returned=int(row.items_returned or 0),
        ))
    
    return response_data

