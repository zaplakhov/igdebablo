"""
Pydantic схемы для уведомлений
"""
from pydantic import BaseModel
from typing import Optional, Dict


class NotificationSettingsUpdate(BaseModel):
    """Схема для обновления настроек уведомлений"""
    telegram_chat_id: Optional[str] = None
    thresholds: Optional[Dict] = None
    is_active: Optional[bool] = None


class NotificationSettingsResponse(BaseModel):
    """Схема ответа с настройками уведомлений"""
    id: int
    telegram_chat_id: Optional[str] = None
    thresholds_json: Optional[Dict] = None
    is_active: bool

    class Config:
        from_attributes = True


class NotificationLogResponse(BaseModel):
    """Схема ответа с историей уведомлений"""
    id: int
    type: str
    message: str
    sent_at: str

    class Config:
        from_attributes = True

