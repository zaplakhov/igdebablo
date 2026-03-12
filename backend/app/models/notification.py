"""
Module: notification_models
Role: Structured seller-safety settings and journal for Telegram + inbox delivery
Source of Truth: backend/app/models/notification.py

Uses:
  app.database:Base: true
  app.models.user:User: true
  sqlalchemy:Column: true
  sqlalchemy.orm:relationship: true

Used by:
  backend/app/services/notification_service.py:NotificationService: true
  backend/app/services/alert_service.py:AlertService: true
  backend/app/api/notifications.py:get_notification_settings: true

Glossary: ai/glossary/analytics.md
"""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class Notification(Base):
    """Настройки seller-safety уведомлений пользователя."""

    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    thresholds_json = Column(JSON, nullable=True)
    settings_json = Column(JSON, nullable=True)
    rules_json = Column(JSON, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, server_default="true")
    last_check_at = Column(DateTime(timezone=True), nullable=True)
    last_test_at = Column(DateTime(timezone=True), nullable=True)
    last_digest_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="notifications")


class NotificationLog(Base):
    """Единый журнал seller-safety событий для inbox и Telegram."""

    __tablename__ = "notification_log"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String, nullable=False)
    rule_code = Column(String, nullable=True, index=True)
    severity = Column(String, nullable=False, server_default="info")
    state = Column(String, nullable=False, server_default="open")
    title = Column(String, nullable=True)
    message = Column(Text, nullable=False)
    summary = Column(Text, nullable=True)
    fingerprint = Column(String, nullable=True, index=True)
    scope_type = Column(String, nullable=True)
    scope_key = Column(String, nullable=True)
    scope_label = Column(String, nullable=True)
    delivery_mode = Column(String, nullable=False, server_default="instant")
    payload_json = Column(JSON, nullable=True)
    channels_json = Column(JSON, nullable=True)
    repeat_count = Column(Integer, nullable=False, default=0, server_default="0")
    triggered_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    sent_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    telegram_sent_at = Column(DateTime(timezone=True), nullable=True)
    read_at = Column(DateTime(timezone=True), nullable=True)
    cleared_at = Column(DateTime(timezone=True), nullable=True)
    recovered_at = Column(DateTime(timezone=True), nullable=True)
    cooldown_until = Column(DateTime(timezone=True), nullable=True)
    user = relationship("User", back_populates="notification_logs")
