"""
Module: user_schemas
Role: Pydantic-схемы admin/user API с общим impersonation контрактом
Source of Truth: backend/app/schemas/user.py

Uses:
  app.models.user:UserGroup: true
  pydantic:BaseModel: true
  pydantic:EmailStr: true

Used by:
  backend/app/api/users.py:get_user: true
  backend/app/api/users.py:impersonate_user: true
  backend/app/services/auth_service.py:update_profile: true

Glossary: ai/glossary/auth.md
"""
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime

from app.models.user import UserGroup


class UserResponse(BaseModel):
    """Схема ответа с данными пользователя"""
    id: int
    email: str
    nickname: Optional[str] = None
    telegram_id: Optional[str] = None
    telegram_connected: bool = False
    tax_accounting: Optional[str] = None
    is_active: bool
    is_admin: bool
    user_group: UserGroup = UserGroup.FREE
    is_superadmin: bool = False
    can_manage_users: bool = False
    can_change_user_groups: bool = False
    is_impersonating: bool = False
    impersonator_user_id: Optional[int] = None
    impersonator_email: Optional[str] = None
    can_return_to_impersonator: bool = False
    onboarding_completed: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    """Схема для обновления пользователя"""
    is_active: Optional[bool] = None
    is_admin: Optional[bool] = None


class UserGroupUpdate(BaseModel):
    """Схема для смены группы пользователя."""

    user_group: UserGroup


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
