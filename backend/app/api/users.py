"""
Module: users_api
Role: admin endpoints для управления пользователями и impersonation launch
Source of Truth: backend/app/api/users.py

Uses:
  app.api.auth:ADMIN_RETURN_TOKEN_COOKIE: true
  app.api.auth:ACCESS_TOKEN_COOKIE: true
  app.api.auth:set_auth_cookie: true
  app.api.dependencies:get_current_staff_user: true
  app.api.dependencies:get_current_superadmin_user: true
  app.services.admin_service:AdminService: true
  app.services.auth_service:AuthService: true
  fastapi:APIRouter: true
  fastapi:Request: true
  fastapi:Response: true

Used by:
  backend/app/api/tests/test_auth_impersonation_contract.py:test_impersonation_endpoint_sets_effective_and_return_cookies: true
  backend/tests/integration/test_admin_impersonation.py:test_superadmin_can_impersonate_user_and_return_via_logout: true
  src/lib/api.ts:api.users.impersonate: true

Glossary: ai/glossary/auth.md
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.models.user import User
from app.schemas.user import UserGroupUpdate, UserResponse
from app.schemas.auth import UserRegister
from app.api.dependencies import get_current_admin_user, get_current_staff_user, get_current_superadmin_user
from app.api.auth import ADMIN_RETURN_TOKEN_COOKIE, ACCESS_TOKEN_COOKIE, set_auth_cookie
from app.services.auth_service import AuthService
from app.services.admin_service import AdminService

router = APIRouter()


def build_impersonation_error(*, detail: str, status_code: int, code: str) -> JSONResponse:
    """Возвращает стабильный impersonation error payload для frontend mapping."""
    return JSONResponse(status_code=status_code, content={"detail": detail, "code": code})


@router.get("/", response_model=AdminService.get_users.__annotations__.get('return', None))
async def get_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db)
):
    """Получение списка пользователей (только для админов)"""
    return AdminService.get_users(db, skip, limit)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db)
):
    """Получение информации о пользователе"""
    return AdminService.get_user_by_id(db, user_id)


@router.patch("/{user_id}/block", response_model=UserResponse)
async def block_user(
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
): 
    """Блокировка пользователя"""
    return AdminService.block_user(db, user_id, int(getattr(current_user, "id")))


@router.patch("/{user_id}/unblock", response_model=UserResponse)
async def unblock_user(
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Разблокировка пользователя"""
    return AdminService.unblock_user(db, user_id)


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Удаление пользователя"""
    return AdminService.delete_user(db, user_id, int(getattr(current_user, "id")))


class PasswordUpdate(BaseModel):
    """Схема для изменения пароля пользователя"""
    password: str


@router.patch("/{user_id}/password", response_model=UserResponse)
async def update_user_password(
    user_id: int,
    password_data: PasswordUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Изменение пароля пользователя администратором"""
    return AdminService.update_user_password(db, user_id, password_data.password)


@router.post("/", response_model=UserResponse, status_code=201)
async def create_user(
    user_data: UserRegister,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    """Создание нового пользователя (только для админов)"""
    return AuthService.register_user(db, user_data)


@router.patch("/{user_id}/group", response_model=UserResponse)
async def update_user_group(
    user_id: int,
    group_data: UserGroupUpdate,
    current_user: User = Depends(get_current_superadmin_user),
    db: Session = Depends(get_db)
):
    """Смена группы пользователя (только для главного администратора)."""
    return AdminService.update_user_group(db, user_id, group_data.user_group, current_user)


@router.post("/{user_id}/impersonate", response_model=UserResponse)
async def impersonate_user(
    user_id: int,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_superadmin_user),
    db: Session = Depends(get_db),
):
    """Запускает single-hop impersonation для главного администратора."""
    if int(getattr(current_user, "id")) == user_id:
        return build_impersonation_error(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя войти под своим аккаунтом",
            code="self_impersonation",
        )

    target_user = AuthService.get_user_by_id(db, user_id)
    if target_user is None:
        return build_impersonation_error(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден",
            code="user_not_found",
        )
    if not bool(getattr(target_user, "is_active", False)):
        return build_impersonation_error(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя войти под заблокированным пользователем",
            code="inactive_target",
        )

    return_token = AuthService.create_token_for_user(current_user)
    access_token = AuthService.create_token_for_user(target_user, impersonator=current_user)

    set_auth_cookie(request, response, key=ADMIN_RETURN_TOKEN_COOKIE, token=return_token)
    set_auth_cookie(request, response, key=ACCESS_TOKEN_COOKIE, token=access_token)

    return AuthService.build_user_session_payload(
        target_user,
        impersonation_claims={
            "is_impersonating": True,
            "impersonator_user_id": int(getattr(current_user, "id")),
            "impersonator_email": getattr(current_user, "email"),
        },
        can_return=True,
    )
