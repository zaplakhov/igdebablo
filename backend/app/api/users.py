"""
API роуты для управления пользователями (admin)
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.models.user import User
from app.schemas.user import UserGroupUpdate, UserResponse
from app.schemas.auth import UserRegister
from app.api.dependencies import get_current_admin_user, get_current_staff_user, get_current_superadmin_user
from app.services.auth_service import AuthService
from app.services.admin_service import AdminService

router = APIRouter()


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
