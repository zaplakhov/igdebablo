"""
Module: auth
Role: утилиты JWT и password auth для backend auth flow
Source of Truth: backend/app/utils/auth.py

Uses:
  app.config:settings: true
  bcrypt:checkpw: true
  bcrypt:gensalt: true
  bcrypt:hashpw: true
  jwt:decode: true
  jwt:encode: true

Used by:
  backend/app/api/dependencies.py:get_current_user: true
  backend/app/api/tests/test_user_group_contract.py:_auth_headers: true
  backend/app/services/auth_service.py:AuthService.create_token_for_user: true
  backend/tests/integration/test_admin_user_groups.py:_auth_headers: true

Glossary: ai/glossary/auth.md
"""
from datetime import datetime, timedelta
from typing import Any, Optional
import jwt
from jwt.exceptions import InvalidTokenError
import bcrypt
from app.config import settings


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверка пароля"""
    try:
        password_bytes = plain_password.encode('utf-8')
        hash_bytes = hashed_password.encode('utf-8')
        return bcrypt.checkpw(password_bytes, hash_bytes)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Хеширование пароля"""
    password_bytes = password.encode('utf-8')
    # Ограничиваем до 72 байт (ограничение bcrypt)
    if len(password_bytes) > 72:
        password_bytes = password_bytes[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password_bytes, salt).decode('utf-8')


def create_access_token(data: dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Создание JWT токена"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM
    )
    return encoded_jwt


def decode_access_token(token: str) -> Optional[dict[str, Any]]:
    """Декодирование JWT токена"""
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except InvalidTokenError:
        return None


def get_impersonation_claims(payload: dict[str, Any]) -> dict[str, Any]:
    """Нормализует impersonation claims из JWT payload."""
    impersonator_user_id = payload.get("impersonator_user_id")
    try:
        normalized_impersonator_user_id = int(impersonator_user_id) if impersonator_user_id is not None else None
    except (TypeError, ValueError):
        normalized_impersonator_user_id = None

    return {
        "is_impersonating": bool(payload.get("is_impersonating")),
        "impersonator_user_id": normalized_impersonator_user_id,
        "impersonator_email": payload.get("impersonator_email"),
    }
