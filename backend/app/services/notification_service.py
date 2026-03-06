"""
Сервис для управления уведомлениями
"""
from sqlalchemy.orm import Session
from typing import List, Optional
import logging

from app.models.notification import Notification, NotificationLog
from app.schemas.notification import (
    NotificationSettingsUpdate,
    NotificationSettingsResponse
)

logger = logging.getLogger(__name__)


class NotificationService:
    """Сервис для управления уведомлениями"""

    @staticmethod
    def get_settings(db: Session, user_id: int) -> Notification:
        """
        Получение настроек уведомлений пользователя

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            Объект настроек уведомлений
        """
        settings = db.query(Notification).filter(
            Notification.user_id == user_id
        ).first()

        if not settings:
            # Создаем настройки по умолчанию
            settings = Notification(
                user_id=user_id,
                thresholds_json={
                    "min_roi": 50,
                    "min_margin": 20,
                    "alert_on_loss": True
                },
                is_active=True
            )
            db.add(settings)
            db.commit()
            db.refresh(settings)

        return settings

    @staticmethod
    def update_settings(
        db: Session,
        user_id: int,
        settings_update: NotificationSettingsUpdate
    ) -> Notification:
        """
        Обновление настроек уведомлений

        Args:
            db: Сессия БД
            user_id: ID пользователя
            settings_update: Данные для обновления

        Returns:
            Обновленный объект настроек
        """
        settings = NotificationService.get_settings(db, user_id)

        if settings_update.telegram_chat_id is not None:
            settings.telegram_chat_id = settings_update.telegram_chat_id
        if settings_update.thresholds is not None:
            settings.thresholds_json = settings_update.thresholds
        if settings_update.is_active is not None:
            settings.is_active = settings_update.is_active

        db.commit()
        db.refresh(settings)
        return settings

    @staticmethod
    def get_history(
        db: Session,
        user_id: int,
        limit: int = 50
    ) -> List[NotificationLog]:
        """
        Получение истории уведомлений

        Args:
            db: Сессия БД
            user_id: ID пользователя
            limit: Максимальное количество записей

        Returns:
            Список записей уведомлений
        """
        return db.query(NotificationLog).filter(
            NotificationLog.user_id == user_id
        ).order_by(NotificationLog.sent_at.desc()).limit(limit).all()

    @staticmethod
    def verify_telegram_configured(db: Session, user_id: int) -> bool:
        """
        Проверка, настроен ли Telegram chat ID

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            True если настроен, иначе False
        """
        settings = db.query(Notification).filter(
            Notification.user_id == user_id
        ).first()

        return settings is not None and settings.telegram_chat_id is not None

    @staticmethod
    def get_telegram_chat_id(db: Session, user_id: int) -> Optional[str]:
        """
        Получение Telegram chat ID пользователя

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            Telegram chat ID или None
        """
        settings = db.query(Notification).filter(
            Notification.user_id == user_id
        ).first()

        return settings.telegram_chat_id if settings else None
