"""API аудита классификации финансовых строк WB."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_active_user
from app.database import get_db
from app.models.user import User
from app.schemas.wb import WBClassificationAuditResponse
from app.services.wb_classification_audit_service import WBClassificationAuditService


router = APIRouter()


@router.get("/classification-audit", response_model=WBClassificationAuditResponse)
async def get_classification_audit(
    date_from: date = Query(...),
    date_to: date = Query(...),
    wb_account_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> WBClassificationAuditResponse:
    """Показывает, есть ли в периоде денежные строки WB вне надежного PnL."""
    return WBClassificationAuditService.build_audit(
        db,
        user_id=current_user.id,
        date_from=date_from,
        date_to=date_to,
        wb_account_id=wb_account_id,
    )
