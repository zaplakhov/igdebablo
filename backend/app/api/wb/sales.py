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
from app.schemas.wb import SalesDataResponse, UnitEconomicsResponse, DashboardKPIs
from app.services.wb_service import WBService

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
    sales = WBService.get_sales_data(
        db, current_user.id, date_from, date_to, category, sku, wb_account_id, delivery_type
    )
    return sales


@router.get("/unit-economics", response_model=list[UnitEconomicsResponse])
async def get_unit_economics(
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    group_by: str = Query("sku", regex="^(sku|category)$"),
    category: Optional[str] = Query(None),
    sku: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение unit economics данных"""
    economics = WBService.get_unit_economics(
        db, current_user.id, date_from, date_to, group_by, category, sku
    )
    return economics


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
    kpis = WBService.get_dashboard_kpis(
        db, current_user.id, date_from, date_to, wb_account_id, delivery_type
    )
    return kpis
