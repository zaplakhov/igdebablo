"""
Сервис аутентификации
"""
from typing import Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.models.user import User, UserGroup
from app.schemas.auth import UserRegister, UserResponse
from app.schemas.user import ProfileUpdate
from app.utils.auth import verify_password, get_password_hash, create_access_token
from datetime import timedelta
from app.config import settings


class AuthService:
    """Сервис для работы с аутентификацией"""

    @staticmethod
    def register_user(db: Session, user_data: UserRegister) -> User:
        """Регистрация нового пользователя"""
        # Проверяем, существует ли пользователь
        existing_user = db.query(User).filter(User.email == user_data.email).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Пользователь с таким email уже существует"
            )

        # Создаем нового пользователя
        hashed_password = get_password_hash(user_data.password)
        new_user = User(
            email=user_data.email,
            password_hash=hashed_password,
            is_active=True,
            is_admin=False,
            user_group=UserGroup.FREE,
            is_superadmin=False,
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user

    @staticmethod
    def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
        """Аутентификация пользователя"""
        user = db.query(User).filter(User.email == email).first()
        if not user:
            return None
        if not verify_password(password, user.password_hash):
            return None
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Пользователь заблокирован"
            )
        return user

    @staticmethod
    def create_token_for_user(user: User) -> str:
        """Создание токена для пользователя"""
        access_token_expires = timedelta(
            minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
        )
        token_data = {"sub": str(user.id), "email": user.email}
        access_token = create_access_token(
            data=token_data, expires_delta=access_token_expires
        )
        return access_token

    @staticmethod
    def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
        """Получение пользователя по ID"""
        return db.query(User).filter(User.id == user_id).first()

    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        """Получение пользователя по email"""
        return db.query(User).filter(User.email == email).first()

    @staticmethod
    def update_profile(db: Session, user: User, profile_update: ProfileUpdate) -> User:
        """
        Обновление профиля пользователя

        Args:
            db: Сессия БД
            user: Объект пользователя
            profile_update: Данные для обновления

        Returns:
            Обновленный объект пользователя
        """
        if profile_update.email is not None:
            # Проверяем, не занят ли email другим пользователем
            existing_user = db.query(User).filter(
                User.email == profile_update.email,
                User.id != user.id
            ).first()
            if existing_user:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email уже используется другим пользователем"
                )
            user.email = profile_update.email

        if profile_update.nickname is not None:
            user.nickname = profile_update.nickname

        if profile_update.tax_accounting is not None:
            # Проверяем, что значение из допустимых вариантов
            valid_values = ['none', 'simplified_6_no_vat', 'simplified_6_vat_22', 'general_vat_22']
            if profile_update.tax_accounting not in valid_values:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Недопустимое значение налогового учета. Допустимые значения: {', '.join(valid_values)}"
                )
            user.tax_accounting = profile_update.tax_accounting

        if profile_update.telegram_id is not None:
            # Проверяем, не занят ли telegram_id другим пользователем
            existing_user = db.query(User).filter(
                User.telegram_id == profile_update.telegram_id,
                User.id != user.id
            ).first()
            if existing_user:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Telegram ID уже используется другим пользователем"
                )
            user.telegram_id = profile_update.telegram_id

        if profile_update.password is not None:
            if len(profile_update.password) < 6:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Пароль должен содержать минимум 6 символов"
                )
            user.password_hash = get_password_hash(profile_update.password)

        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def complete_onboarding(db: Session, user: User) -> User:
        """
        Завершение онбординга пользователя

        Args:
            db: Сессия БД
            user: Объект пользователя

        Returns:
            Обновленный объект пользователя
        """
        user.onboarding_completed = True
        db.commit()
        db.refresh(user)
        return user
