"""
API роуты для аутентификации
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from app.database import get_db
from app.config import settings
from app.schemas.auth import UserRegister, UserLogin, UserResponse
from app.schemas.user import ProfileUpdate
from app.services.auth_service import AuthService
from app.api.dependencies import get_current_active_user
from app.models.user import User
from app.utils.auth import get_password_hash

router = APIRouter()

# Получаем limiter из app state (устанавливается в main.py)
def get_limiter():
    from app.main import app
    return app.state.limiter


limiter = get_limiter()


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
    
    # Установка HttpOnly cookie
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        secure=True,  # Включаем для HTTPS (и localhost в большинстве браузеров)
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
    response: Response,
    current_user: User = Depends(get_current_active_user)
):
    """Выход пользователя (удаление cookie)"""
    response.delete_cookie("access_token")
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

