"""
Module: api_dependencies
Role: загрузка текущего пользователя и auth-aware permission guards
Source of Truth: backend/app/api/dependencies.py

Uses:
  app.database:get_db: true
  app.models.user:User: true
  app.models.user:UserGroup: true
  app.services.auth_service:AuthService: true
  app.utils.auth:decode_access_token: true
  app.utils.auth:get_impersonation_claims: true
  fastapi:Depends: true
  fastapi:Request: true

Used by:
  backend/app/api/auth.py:get_current_user_info: true
  backend/app/api/users.py:get_users: true
  backend/app/api/users.py:impersonate_user: true

Glossary: ai/glossary/auth.md
"""
from typing import Any, cast

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserGroup
from app.utils.auth import decode_access_token, get_impersonation_claims
from app.services.auth_service import AuthService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

async def get_token_from_request(request: Request):
    # Пытаемся получить токен из cookies
    token = request.cookies.get("access_token")
    if token:
        if token.startswith("Bearer "):
            return token.split(" ")[1]
        return token
    
    # Пытаемся получить из заголовка Authorization
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header.split(" ")[1]
    
    return None

async def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
) -> User:
    """Получение текущего пользователя из JWT токена (Cookie или Header)"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Не удалось подтвердить учетные данные",
        headers={"WWW-Authenticate": "Bearer"},
    )

    token = await get_token_from_request(request)
    
    if token is None:
        raise credentials_exception

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id = cast(dict[str, Any], payload).get("sub")
    if user_id is None:
        raise credentials_exception

    user = AuthService.get_user_by_id(db, int(user_id))
    if user is None:
        raise credentials_exception

    return _build_session_user(request, user, payload)


def _build_session_user(request: Request, user: User, payload: dict[str, Any]) -> User:
    """Собирает session-aware пользователя с impersonation metadata."""
    if not cast(bool, user.is_active):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Пользователь заблокирован"
        )

    impersonation_claims = get_impersonation_claims(cast(dict[str, Any], payload))
    return AuthService.build_user_session_payload(
        user,
        impersonation_claims=impersonation_claims,
        can_return=bool(request.cookies.get("admin_return_token")),
    )


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Получение активного пользователя"""
    if not cast(bool, current_user.is_active):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Пользователь неактивен"
        )
    return current_user


async def get_current_staff_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Получение пользователя с доступом к staff-разделам."""
    current_group = cast(UserGroup, getattr(current_user, "user_group"))
    if current_group not in {UserGroup.ADMIN, UserGroup.MODERATOR}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа"
        )
    return current_user


async def get_current_admin_user(
    current_user: User = Depends(get_current_staff_user)
) -> User:
    """Получение администратора с правом управлять пользователями."""
    current_group = cast(UserGroup, getattr(current_user, "user_group"))
    if current_group != UserGroup.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа"
        )
    return current_user


async def get_current_superadmin_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Получение главного администратора."""
    if cast(bool, getattr(current_user, "is_impersonating", False)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нельзя начать вложенную имперсонацию"
        )

    current_group = cast(UserGroup, getattr(current_user, "user_group"))
    if current_group != UserGroup.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа"
        )

    if not cast(bool, current_user.is_superadmin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа"
        )
    return current_user
