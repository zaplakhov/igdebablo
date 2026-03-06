"""
Сервис для управления пользователями (admin-only)
"""
from typing import List
from sqlalchemy.orm import Session
from sqlalchemy import func
from fastapi import HTTPException, status
from app.models.user import User
from app.schemas.user import UserUpdate, UserListResponse
from app.schemas.auth import UserRegister
from app.utils.auth import get_password_hash


class AdminService:
    """Сервис для управления пользователями (только для админов)"""

    @staticmethod
    def get_users(db: Session, skip: int = 0, limit: int = 100) -> UserListResponse:
        """
        Получение списка пользователей

        Args:
            db: Сессия БД
            skip: Пропустить записей
            limit: Лимит записей

        Returns:
            Список пользователей с общим количеством
        """
        total = db.query(User).count()
        users = db.query(User).offset(skip).limit(limit).all()

        return UserListResponse(users=users, total=total)

    @staticmethod
    def get_user_by_id(db: Session, user_id: int) -> User:
        """
        Получение пользователя по ID

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            Объект пользователя

        Raises:
            HTTPException: Если пользователь не найден
        """
        user = db.query(User).filter(User.id == user_id).first()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Пользователь не найден"
            )

        return user

    @staticmethod
    def block_user(db: Session, user_id: int, current_user_id: int) -> User:
        """
        Блокировка пользователя

        Args:
            db: Сессия БД
            user_id: ID пользователя для блокировки
            current_user_id: ID текущего пользователя

        Returns:
            Объект пользователя

        Raises:
            HTTPException: Если пользователь не найден или пытается заблокировать себя
        """
        user = AdminService.get_user_by_id(db, user_id)

        if user.id == current_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Нельзя заблокировать самого себя"
            )

        user.is_active = False
        db.commit()
        db.refresh(user)

        return user

    @staticmethod
    def unblock_user(db: Session, user_id: int) -> User:
        """
        Разблокировка пользователя

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            Объект пользователя

        Raises:
            HTTPException: Если пользователь не найден
        """
        user = AdminService.get_user_by_id(db, user_id)

        user.is_active = True
        db.commit()
        db.refresh(user)

        return user

    @staticmethod
    def delete_user(db: Session, user_id: int, current_user_id: int) -> dict:
        """
        Удаление пользователя

        Args:
            db: Сессия БД
            user_id: ID пользователя
            current_user_id: ID текущего пользователя

        Returns:
            Сообщение об успешном удалении

        Raises:
            HTTPException: Если пользователь не найден или пытается удалить себя
        """
        user = AdminService.get_user_by_id(db, user_id)

        if user.id == current_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Нельзя удалить самого себя"
            )

        db.delete(user)
        db.commit()

        return {"message": "Пользователь успешно удален"}

    @staticmethod
    def update_user_password(db: Session, user_id: int, new_password: str) -> User:
        """
        Изменение пароля пользователя

        Args:
            db: Сессия БД
            user_id: ID пользователя
            new_password: Новый пароль

        Returns:
            Объект пользователя

        Raises:
            HTTPException: Если пользователь не найден или пароль слишком короткий
        """
        user = AdminService.get_user_by_id(db, user_id)

        if len(new_password) < 6:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Пароль должен содержать минимум 6 символов"
            )

        user.password_hash = get_password_hash(new_password)
        db.commit()
        db.refresh(user)

        return user
