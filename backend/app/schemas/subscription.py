"""
Pydantic схемы для подписок
"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.models.subscription import SubscriptionPlan, SubscriptionStatus


class SubscriptionResponse(BaseModel):
    """Схема ответа с данными подписки"""
    id: int
    plan: SubscriptionPlan
    status: SubscriptionStatus
    expires_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class SubscriptionUpdate(BaseModel):
    """Схема для обновления подписки"""
    plan: Optional[SubscriptionPlan] = None
    status: Optional[SubscriptionStatus] = None

