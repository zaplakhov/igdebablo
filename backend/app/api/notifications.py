"""
API роуты для управления уведомлениями
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models.user import User
from app.schemas.notification import (
    NotificationSettingsUpdate,
    NotificationSettingsResponse,
    NotificationLogResponse
)
from app.api.dependencies import get_current_active_user
from app.services.alert_service import AlertService
from app.services.notification_service import NotificationService

router = APIRouter()


@router.get("/settings", response_model=NotificationSettingsResponse)
async def get_notification_settings(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Получение настроек уведомлений"""
    return NotificationService.get_settings(db, current_user.id)


@router.patch("/settings", response_model=NotificationSettingsResponse)
async def update_notification_settings(
    settings_update: NotificationSettingsUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Обновление настроек уведомлений"""
    return NotificationService.update_settings(db, current_user.id, settings_update)


@router.post("/test")
async def test_notification(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Отправка тестового уведомления"""
    if not NotificationService.verify_telegram_configured(db, current_user.id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telegram chat ID не настроен"
        )

    from app.services.telegram_service import TelegramService
    telegram_service = TelegramService()

    telegram_chat_id = NotificationService.get_telegram_chat_id(db, current_user.id)

    sent = await telegram_service.send_message(
        telegram_chat_id,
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
    return NotificationService.get_history(db, current_user.id, limit)

