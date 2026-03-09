"""
Dependencies для FastAPI роутов
"""
from typing import Any, cast

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserGroup
from app.utils.auth import decode_access_token
from app.services.auth_service import AuthService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


from fastapi import Request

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

    if not cast(bool, user.is_active):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Пользователь заблокирован"
        )

    return user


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
    current_user: User = Depends(get_current_admin_user)
) -> User:
    """Получение главного администратора."""
    if not cast(bool, current_user.is_superadmin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа"
        )
    return current_user
