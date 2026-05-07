"""
API роуты для данных о продажах и KPI Wildberries
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import date
from typing import Optional

from app.database import get_db
from app.models.user import User
from app.api.dependencies import get_current_active_user
from app.schemas.wb import SalesDataResponse, DashboardKPIs
from app.services.wb_kpis_service import WBKPIsService
from app.services.wb_query_service import WBQueryService

router = APIRouter()


@router.get("/sales", response_model=list[SalesDataResponse])
async def get_sales(
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    category: Optional[str] = Query(None),
    sku: Optional[str] = Query(None),
    wb_account_id: Optional[int] = Query(None),
    delivery_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение данных о продажах с фильтрами"""
    sales = WBQueryService.get_sales_data(
        db, current_user.id, date_from, date_to, category, sku, wb_account_id, delivery_type
    )
    return sales


@router.get("/dashboard", response_model=DashboardKPIs)
async def get_dashboard_kpis(
    date_from: date = Query(...),
    date_to: date = Query(...),
    wb_account_id: Optional[int] = Query(None),
    delivery_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение KPI для дашборда"""
    kpis = WBKPIsService.get_dashboard_kpis(
        db, current_user.id, date_from, date_to, wb_account_id, delivery_type
    )
    return kpis
