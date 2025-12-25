"""
API роуты для управления подписками
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.subscription import SubscriptionPlan
from app.schemas.subscription import SubscriptionResponse, SubscriptionUpdate
from app.api.dependencies import get_current_active_user
from app.services.subscription_service import SubscriptionService

router = APIRouter()


@router.get("/current", response_model=SubscriptionResponse)
async def get_current_subscription(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Получение текущей подписки"""
    subscription = SubscriptionService.get_user_subscription(db, current_user.id)
    return subscription


@router.post("/upgrade", response_model=SubscriptionResponse)
async def upgrade_subscription(
    plan: SubscriptionPlan,
    duration_days: int = 30,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Обновление подписки (в реальном приложении здесь будет интеграция с платежной системой)"""
    subscription = SubscriptionService.upgrade_subscription(
        db=db,
        user_id=current_user.id,
        new_plan=plan,
        duration_days=duration_days
    )
    return subscription


@router.get("/check-access")
async def check_access(
    required_plan: SubscriptionPlan = SubscriptionPlan.BASIC,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Проверка доступа к функциям подписки"""
    has_access = SubscriptionService.check_subscription_access(
        db=db,
        user_id=current_user.id,
        required_plan=required_plan
    )
    return {
        "has_access": has_access,
        "required_plan": required_plan.value,
        "current_subscription": SubscriptionService.get_user_subscription(db, current_user.id).plan.value
    }

