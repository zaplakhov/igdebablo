"""
Module: auth_api
Role: auth endpoints и lifecycle auth cookies включая impersonation restore path
Source of Truth: backend/app/api/auth.py

Uses:
  app.api.dependencies:get_current_active_user: true
  app.config:settings: true
  app.database:get_db: true
  app.schemas.auth:AuthLogoutResponse: true
  app.schemas.auth:UserRegister: true
  app.schemas.auth:UserResponse: true
  app.services.auth_service:AuthService: true
  fastapi:APIRouter: true
  fastapi:Request: true
  fastapi:Response: true

Used by:
  backend/app/api/tests/test_auth_impersonation_contract.py:test_logout_restores_superadmin_when_return_cookie_present: true
  src/app/(app)/layout.tsx:handleLogout: true

Glossary: ai/glossary/auth.md
"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings
from app.schemas.auth import AuthLogoutResponse, UserRegister, UserResponse
from app.schemas.user import ProfileUpdate
from app.services.auth_service import AuthService
from app.api.dependencies import get_current_active_user, get_token_from_request
from app.models.user import User
from app.utils.auth import decode_access_token, get_impersonation_claims

router = APIRouter()

ACCESS_TOKEN_COOKIE = "access_token"
ADMIN_RETURN_TOKEN_COOKIE = "admin_return_token"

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


def set_auth_cookie(request: Request, response: Response, *, key: str, token: str) -> None:
    """Устанавливает auth cookie с единой policy."""
    response.set_cookie(
        key=key,
        value=f"Bearer {token}",
        httponly=True,
        secure=should_use_secure_auth_cookie(request),
        samesite="lax",
        max_age=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def clear_auth_cookie(request: Request, response: Response, *, key: str) -> None:
    """Удаляет auth cookie с той же security policy."""
    response.delete_cookie(
        key,
        httponly=True,
        samesite="lax",
        secure=should_use_secure_auth_cookie(request),
    )


def clear_all_auth_cookies(request: Request, response: Response) -> None:
    """Очищает обе auth cookies."""
    clear_auth_cookie(request, response, key=ACCESS_TOKEN_COOKIE)
    clear_auth_cookie(request, response, key=ADMIN_RETURN_TOKEN_COOKIE)


def build_auth_error_response(request: Request, *, detail: str, status_code: int, code: str | None = None) -> JSONResponse:
    """Возвращает error response с гарантированной очисткой auth cookies."""
    payload = {"detail": detail}
    if code:
        payload["code"] = code

    response = JSONResponse(status_code=status_code, content=payload)
    clear_all_auth_cookies(request, response)
    return response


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
    clear_auth_cookie(request, response, key=ADMIN_RETURN_TOKEN_COOKIE)
    set_auth_cookie(request, response, key=ACCESS_TOKEN_COOKIE, token=access_token)
    
    return {"message": "Успешный вход", "user_id": user.id}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user)
):
    """Получение информации о текущем пользователе"""
    return current_user


@router.post("/logout", response_model=AuthLogoutResponse)
async def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Выход пользователя или восстановление superadmin после impersonation."""
    access_token = await get_token_from_request(request)
    payload = decode_access_token(access_token) if access_token else None
    impersonation_claims = get_impersonation_claims(payload or {}) if payload else {}

    if not impersonation_claims.get("is_impersonating"):
        clear_all_auth_cookies(request, response)
        return {
            "mode": "logged_out",
            "user": None,
            "message": "Выход выполнен успешно",
        }

    return_token = request.cookies.get(ADMIN_RETURN_TOKEN_COOKIE)
    if not return_token:
        return build_auth_error_response(
            request,
            detail="Не найдена исходная сессия администратора",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="missing_admin_session",
        )

    if return_token.startswith("Bearer "):
        return_token = return_token.split(" ", 1)[1]

    try:
        admin_user = AuthService.restore_admin_from_return_token(db, return_token)
    except HTTPException as error:
        return build_auth_error_response(
            request,
            detail=str(error.detail),
            status_code=error.status_code,
            code="invalid_return_session",
        )

    restored_access_token = AuthService.create_token_for_user(admin_user)
    restored_user = AuthService.build_user_session_payload(admin_user)
    set_auth_cookie(request, response, key=ACCESS_TOKEN_COOKIE, token=restored_access_token)
    clear_auth_cookie(request, response, key=ADMIN_RETURN_TOKEN_COOKIE)

    return {
        "mode": "restored_admin",
        "user": restored_user,
        "message": "Сессия главного администратора восстановлена",
    }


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
