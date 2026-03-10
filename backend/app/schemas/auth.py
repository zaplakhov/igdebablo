"""
Module: auth_schemas
Role: Pydantic-схемы auth API и logout/impersonation контракта
Source of Truth: backend/app/schemas/auth.py

Uses:
  app.models.user:UserGroup: true
  pydantic:BaseModel: true
  pydantic:EmailStr: true

Used by:
  backend/app/api/auth.py:get_current_user_info: true
  backend/app/api/auth.py:logout: true
  backend/app/api/auth.py:register: true
  backend/app/services/auth_service.py:AuthService.register_user: true

Glossary: ai/glossary/auth.md
"""
from pydantic import BaseModel, EmailStr
from typing import Optional

from app.schemas.user import UserResponse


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


class AuthLogoutResponse(BaseModel):
    """Ответ logout с обычным выходом или восстановлением админа."""

    mode: str
    user: Optional[UserResponse] = None
    message: str
