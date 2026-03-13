"""
Сервис для работы с Telegram
"""
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from fastapi import HTTPException, status
from datetime import datetime, timedelta, timezone
import secrets
import logging
from typing import Any, cast

from app.models.user import User
from app.models.telegram_binding import TelegramBindingCode
from app.config import settings
from app.services.notification_service import NotificationService


logger = logging.getLogger(__name__)


class TelegramService:
    """Сервис для работы с Telegram"""

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)

    @staticmethod
    def generate_binding_code(db: Session, user_id: int) -> dict:
        """
        Генерация уникального кода для привязки Telegram аккаунта

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            Словарь с кодом и информацией
        """
        # Генерируем 6-значный код
        code = secrets.token_hex(3).upper()[:6]  # 6 символов

        # Удаляем старые коды пользователя
        db.query(TelegramBindingCode).filter(
            TelegramBindingCode.user_id == user_id
        ).delete()

        # Сохраняем код в базу данных
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
        binding_code = TelegramBindingCode(
            code=code,
            user_id=user_id,
            expires_at=expires_at
        )
        db.add(binding_code)
        db.commit()

        return {
            "code": code,
            "expires_in": 300,  # секунд
            "bot_username": settings.TELEGRAM_BOT_USERNAME,
            "instructions": f"Откройте Telegram, найдите бота @{settings.TELEGRAM_BOT_USERNAME} и отправьте ему этот код"
        }

    @staticmethod
    def bind_telegram(db: Session, code: str, telegram_id: str) -> dict:
        """
        Привязка Telegram ID к пользователю по коду

        Args:
            db: Сессия БД
            code: Код привязки
            telegram_id: Telegram ID

        Returns:
            Словарь с результатом привязки

        Raises:
            HTTPException: Если код не найден, истек или Telegram ID уже занят
        """
        # Ищем код в базе данных
        binding_code = db.query(TelegramBindingCode).filter(
            TelegramBindingCode.code == code.upper()
        ).first()

        if not binding_code:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Код не найден или истек"
            )

        # Проверяем срок действия
        binding_code = cast(Any, binding_code)
        if datetime.now(timezone.utc) > TelegramService._as_utc(binding_code.expires_at):
            db.delete(binding_code)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Код истек. Пожалуйста, сгенерируйте новый код"
            )

        user_id = binding_code.user_id

        # Проверяем, не занят ли telegram_id другим пользователем
        existing_user = db.query(User).filter(
            User.telegram_id == telegram_id,
            User.id != user_id
        ).first()

        if existing_user:
            db.delete(binding_code)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Этот Telegram ID уже привязан к другому аккаунту"
            )

        # Обновляем пользователя
        user = cast(Any, db.query(User).filter(User.id == user_id).first())
        if not user:
            db.delete(binding_code)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Пользователь не найден"
            )

        user.telegram_id = telegram_id
        db.delete(binding_code)  # Удаляем использованный код
        db.commit()

        try:
            NotificationService.ensure_user_settings(db, cast(int, user.id))
        except SQLAlchemyError as exc:
            db.rollback()
            logger.warning(
                "Telegram привязан, но notification settings не инициализированы для user_id=%s: %s",
                cast(int, user.id),
                exc,
            )

        db.refresh(user)

        return {
            "message": "Telegram успешно привязан",
            "user_id": user.id,
            "telegram_id": user.telegram_id
        }

    @staticmethod
    def check_binding_code(db: Session, code: str, user_id: int) -> dict:
        """
        Проверка статуса кода привязки

        Args:
            db: Сессия БД
            code: Код привязки
            user_id: ID пользователя

        Returns:
            Словарь со статусом кода
        """
        binding_code = db.query(TelegramBindingCode).filter(
            TelegramBindingCode.code == code.upper()
        ).first()

        if not binding_code:
            return {
                "valid": False,
                "message": "Код не найден или истек"
            }

        binding_code = cast(Any, binding_code)
        if datetime.now(timezone.utc) > TelegramService._as_utc(binding_code.expires_at):
            db.delete(binding_code)
            db.commit()
            return {
                "valid": False,
                "message": "Код истек"
            }

        if binding_code.user_id != user_id:
            return {
                "valid": False,
                "message": "Код не принадлежит текущему пользователю"
            }

        return {
            "valid": True,
            "expires_at": binding_code.expires_at.timestamp()
        }
