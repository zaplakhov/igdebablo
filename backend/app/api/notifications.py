"""
API роуты для управления уведомлениями
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models.user import User
from app.models.notification import Notification, NotificationLog
from app.schemas.notification import (
    NotificationSettingsUpdate,
    NotificationSettingsResponse,
    NotificationLogResponse
)
from app.api.dependencies import get_current_active_user
from app.services.alert_service import AlertService

router = APIRouter()


@router.get("/settings", response_model=NotificationSettingsResponse)
async def get_notification_settings(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Получение настроек уведомлений"""
    settings = db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).first()

    if not settings:
        # Создаем настройки по умолчанию
        settings = Notification(
            user_id=current_user.id,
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


@router.patch("/settings", response_model=NotificationSettingsResponse)
async def update_notification_settings(
    settings_update: NotificationSettingsUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Обновление настроек уведомлений"""
    settings = db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).first()

    if not settings:
        settings = Notification(user_id=current_user.id)
        db.add(settings)

    if settings_update.telegram_chat_id is not None:
        settings.telegram_chat_id = settings_update.telegram_chat_id
    if settings_update.thresholds is not None:
        settings.thresholds_json = settings_update.thresholds
    if settings_update.is_active is not None:
        settings.is_active = settings_update.is_active

    db.commit()
    db.refresh(settings)
    return settings


@router.post("/test")
async def test_notification(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Отправка тестового уведомления"""
    settings = db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).first()

    if not settings or not settings.telegram_chat_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telegram chat ID не настроен"
        )

    from app.services.telegram_service import TelegramService
    telegram_service = TelegramService()
    
    sent = await telegram_service.send_message(
        settings.telegram_chat_id,
        "✅ <b>Тестовое уведомление</b>\n\nЭто тестовое сообщение от И где бабло?."
    )

    if not sent:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Не удалось отправить уведомление"
        )

    return {"message": "Тестовое уведомление отправлено"}


@router.post("/check")
async def check_alerts(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Ручная проверка пороговых значений"""
    alerts = await AlertService.check_thresholds(db, current_user.id)
    return {
        "message": "Проверка завершена",
        "alerts_sent": len(alerts),
        "alerts": alerts
    }


@router.get("/history", response_model=List[NotificationLogResponse])
async def get_notification_history(
    limit: int = 50,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Получение истории уведомлений"""
    logs = db.query(NotificationLog).filter(
        NotificationLog.user_id == current_user.id
    ).order_by(NotificationLog.sent_at.desc()).limit(limit).all()
    
    return logs

