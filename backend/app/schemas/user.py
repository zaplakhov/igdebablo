"""
Pydantic схемы для пользователей
"""
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


class UserResponse(BaseModel):
    """Схема ответа с данными пользователя"""
    id: int
    email: str
    nickname: Optional[str] = None
    telegram_id: Optional[str] = None
    tax_accounting: Optional[str] = None
    is_active: bool
    is_admin: bool
    onboarding_completed: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    """Схема для обновления пользователя"""
    is_active: Optional[bool] = None
    is_admin: Optional[bool] = None


class ProfileUpdate(BaseModel):
    """Схема для обновления профиля пользователя"""
    email: Optional[EmailStr] = None
    nickname: Optional[str] = None
    password: Optional[str] = None
    telegram_id: Optional[str] = None
    tax_accounting: Optional[str] = None


class UserListResponse(BaseModel):
    """Схема ответа со списком пользователей"""
    users: List[UserResponse]
    total: int

