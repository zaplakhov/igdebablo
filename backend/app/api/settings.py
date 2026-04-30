"""
API роуты пользовательских настроек.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_active_user
from app.database import get_db
from app.models.kpi_thresholds import KPIThresholds
from app.models.user import User
from app.schemas.settings import KPIThresholdsResponse, KPIThresholdsUpdate

router = APIRouter()


def _get_or_create_thresholds(db: Session, user_id: int) -> KPIThresholds:
    thresholds = db.query(KPIThresholds).filter(KPIThresholds.user_id == user_id).first()
    if thresholds:
        return thresholds

    thresholds = KPIThresholds(user_id=user_id)
    db.add(thresholds)
    db.commit()
    db.refresh(thresholds)
    return thresholds


@router.get("/kpi-thresholds", response_model=KPIThresholdsResponse)
async def get_kpi_thresholds(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    return _get_or_create_thresholds(db, current_user.id)


@router.put("/kpi-thresholds", response_model=KPIThresholdsResponse)
async def update_kpi_thresholds(
    payload: KPIThresholdsUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    thresholds = _get_or_create_thresholds(db, current_user.id)
    for field_name, value in payload.model_dump().items():
        setattr(thresholds, field_name, value)

    db.add(thresholds)
    db.commit()
    db.refresh(thresholds)
    return thresholds
