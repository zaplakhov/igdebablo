"""
Module: auth_service
Role: бизнес-логика регистрации, login session и impersonation auth helpers
Source of Truth: backend/app/services/auth_service.py

Uses:
  app.config:settings: true
  app.models.user:User: true
  app.models.user:UserGroup: true
  app.schemas.auth:UserRegister: true
  app.schemas.user:ProfileUpdate: true
  app.utils.auth:create_access_token: true
  app.utils.auth:decode_access_token: true
  app.utils.auth:get_impersonation_claims: true
  app.utils.auth:get_password_hash: true
  app.utils.auth:verify_password: true

Used by:
  backend/app/api/auth.py:login: true
  backend/app/api/auth.py:logout: true
  backend/app/api/auth.py:register: true
  backend/app/api/dependencies.py:get_current_user: true
  backend/app/api/users.py:impersonate_user: true

Glossary: ai/glossary/auth.md
"""
from datetime import timedelta
from typing import Any, Optional

from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.user import User, UserGroup
from app.schemas.auth import UserRegister
from app.schemas.user import ProfileUpdate
from app.utils.auth import (
    create_access_token,
    decode_access_token,
    get_impersonation_claims,
    get_password_hash,
    verify_password,
)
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
    def create_token_for_user(user: User, *, impersonator: Optional[User] = None) -> str:
        """Создание токена для пользователя"""
        access_token_expires = timedelta(
            minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
        )
        token_data = {"sub": str(user.id), "email": user.email}
        if impersonator is not None:
            token_data.update(
                {
                    "is_impersonating": True,
                    "impersonator_user_id": int(getattr(impersonator, "id")),
                    "impersonator_email": getattr(impersonator, "email"),
                }
            )
        access_token = create_access_token(
            data=token_data, expires_delta=access_token_expires
        )
        return access_token

    @staticmethod
    def build_user_session_payload(
        user: User,
        *,
        impersonation_claims: Optional[dict[str, Any]] = None,
        can_return: bool = False,
    ) -> User:
        """Навешивает transient session-атрибуты на ORM пользователя."""
        claims = impersonation_claims or {}
        setattr(user, "is_impersonating", bool(claims.get("is_impersonating")))
        setattr(user, "impersonator_user_id", claims.get("impersonator_user_id"))
        setattr(user, "impersonator_email", claims.get("impersonator_email"))
        setattr(user, "can_return_to_impersonator", bool(claims.get("is_impersonating")) and can_return)
        return user

    @staticmethod
    def restore_admin_from_return_token(db: Session, token: str) -> User:
        """Восстанавливает исходного администратора из backup cookie."""
        payload = decode_access_token(token)
        if payload is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Сессия возврата недействительна",
            )

        impersonation_claims = get_impersonation_claims(payload)
        if impersonation_claims.get("is_impersonating"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Сессия возврата содержит недопустимый impersonation-контекст",
            )

        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Сессия возврата не содержит пользователя",
            )

        user = AuthService.get_user_by_id(db, int(user_id))
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Не удалось восстановить администратора",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Администратор возврата заблокирован",
            )
        if not user.is_superadmin:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Сессия возврата принадлежит недопустимому пользователю",
            )

        return AuthService.build_user_session_payload(user)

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
