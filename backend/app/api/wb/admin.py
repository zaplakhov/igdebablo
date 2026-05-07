"""
Admin API роуты для Wildberries
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import date
from typing import Optional

from app.database import get_db
from app.models.user import User
from app.api.dependencies import get_current_admin_user
from app.schemas.wb import SalesAnalysisResponse
from app.services.wb_analytics_service import WBAnalyticsService

router = APIRouter()


@router.get("/analyze-sales", response_model=SalesAnalysisResponse)
async def analyze_sales(
    user_id: Optional[int] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    wb_account_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    """Детальный анализ данных о продажах (только для админа)"""
    target_user_id = user_id if user_id and current_user.is_admin else current_user.id
    result = WBAnalyticsService.analyze_sales_data(
        db, target_user_id, date_from, date_to, wb_account_id
    )
    return result
