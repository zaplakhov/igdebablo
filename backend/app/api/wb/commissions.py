"""
API роуты для справочника комиссий Wildberries
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.api.dependencies import get_current_active_user
from app.schemas.wb import (
    WBCommissionCreate,
    WBCommissionResponse,
    CommissionSyncResponse,
)
from app.services.commission_service import CommissionService
from app.models.wb_commission import WBCommission

router = APIRouter()


@router.get("/commissions", response_model=list[WBCommissionResponse])
async def get_commissions(
    active_only: bool = Query(True),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение списка комиссий из справочника"""
    commissions = CommissionService.get_all_commissions(db, active_only=active_only)
    return commissions
