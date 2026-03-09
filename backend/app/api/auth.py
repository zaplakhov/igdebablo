"""
API роуты для аутентификации
"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings
from app.schemas.auth import UserRegister, UserResponse
from app.schemas.user import ProfileUpdate
from app.services.auth_service import AuthService
from app.api.dependencies import get_current_active_user
from app.models.user import User

router = APIRouter()

# Получаем limiter из app state (устанавливается в main.py)
def get_limiter():
    from app.main import app
    return app.state.limiter


limiter = get_limiter()


def should_use_secure_auth_cookie(request: Request) -> bool:
    """Возвращает secure-policy для auth cookie с безопасным production fallback."""
    if settings.AUTH_COOKIE_SECURE is not None:
        return settings.AUTH_COOKIE_SECURE

    if settings.auth_cookie_secure_default:
        return True

    return request.url.scheme == "https"


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register(
    request: Request,
    user_data: UserRegister,
    db: Session = Depends(get_db)
):
    """Регистрация нового пользователя (Rate limit: 5 запросов в минуту)"""
    user = AuthService.register_user(db, user_data)
    return user


@router.post("/login")
@limiter.limit("10/minute")
async def login(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """Вход пользователя и установка HttpOnly cookie (Rate limit: 10 запросов в минуту)"""
    user = AuthService.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = AuthService.create_token_for_user(user)
    secure_cookie = should_use_secure_auth_cookie(request)

    # Установка HttpOnly cookie
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        secure=secure_cookie,
        samesite="lax",
        max_age=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )
    
    return {"message": "Успешный вход", "user_id": user.id}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user)
):
    """Получение информации о текущем пользователе"""
    return current_user


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_active_user)
):
    """Выход пользователя (удаление cookie)"""
    response.delete_cookie("access_token", httponly=True, samesite="lax", secure=should_use_secure_auth_cookie(request))
    return {"message": "Выход выполнен успешно"}


@router.patch("/me", response_model=UserResponse)
async def update_profile(
    profile_update: ProfileUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Обновление профиля текущего пользователя"""
    return AuthService.update_profile(db, current_user, profile_update)


@router.post("/complete-onboarding", response_model=UserResponse)
async def complete_onboarding(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Завершение онбординга пользователя"""
    return AuthService.complete_onboarding(db, current_user)
