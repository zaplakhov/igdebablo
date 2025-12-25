"""
Модели уведомлений
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Notification(Base):
    """Настройки уведомлений пользователя"""
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    telegram_chat_id = Column(String, nullable=True)  # ID чата в Telegram
    thresholds_json = Column(JSON, nullable=True)  # Пороговые значения в JSON
    # Пример: {"min_roi": 50, "min_margin": 20, "alert_on_loss": true}
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Связи
    user = relationship("User", back_populates="notifications")


class NotificationLog(Base):
    """История отправленных уведомлений"""
    __tablename__ = "notification_log"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String, nullable=False)  # Тип уведомления (loss, low_roi, etc.)
    message = Column(Text, nullable=False)  # Текст уведомления
    sent_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    # Связи
    user = relationship("User", back_populates="notification_logs")

