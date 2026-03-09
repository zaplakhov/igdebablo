"""
Pydantic схемы для аутентификации
"""
from pydantic import BaseModel, EmailStr
from typing import Optional

from app.models.user import UserGroup


class UserRegister(BaseModel):
    """Схема для регистрации пользователя"""
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    """Схема для входа пользователя"""
    email: EmailStr
    password: str


class Token(BaseModel):
    """Схема токена доступа"""
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Данные из токена"""
    user_id: Optional[int] = None
    email: Optional[str] = None


class UserResponse(BaseModel):
    """Схема ответа с данными пользователя"""
    id: int
    email: str
    nickname: Optional[str] = None
    telegram_id: Optional[str] = None
    tax_accounting: Optional[str] = None
    is_active: bool
    is_admin: bool
    user_group: UserGroup = UserGroup.FREE
    is_superadmin: bool = False
    can_manage_users: bool = False
    can_change_user_groups: bool = False
    onboarding_completed: bool = False

    class Config:
        from_attributes = True
