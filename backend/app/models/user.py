"""
Module: user_model
Role: Каноническая модель пользователя и статусы доступа/каналов доставки
Source of Truth: backend/app/models/user.py

Uses:
  app.database:Base: true
  app.models.notification:Notification: true
  sqlalchemy.orm:relationship: true

Used by:
  backend/app/api/auth.py:get_current_user_profile: true
  backend/app/services/telegram_binding_service.py:TelegramService.bind_telegram: true
  backend/app/services/notification_service.py:NotificationService.get_settings_snapshot: true

Glossary: ai/glossary/auth.md
"""
import enum

from sqlalchemy import Boolean, Column, DateTime, Enum, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class UserGroup(str, enum.Enum):
    """Канонические группы пользователей."""

    ADMIN = "admin"
    MODERATOR = "moderator"
    SUBSCRIPTION = "subscription"
    FREE = "free"


def user_group_enum_type() -> Enum:
    return Enum(
        UserGroup,
        name="user_group_enum",
        native_enum=False,
        values_callable=lambda enum_cls: [item.value for item in enum_cls],
    )


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    nickname = Column(String, nullable=True)
    telegram_id = Column(String, unique=True, index=True, nullable=True)
    api_token = Column(String, unique=True, index=True, nullable=True)
    tax_accounting = Column(String, nullable=True)  # Налоговый учет: 'none', 'simplified_6_no_vat', 'simplified_6_vat_22', 'general_vat_22'
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    user_group = Column(
        user_group_enum_type(),
        nullable=False,
        default=UserGroup.FREE,
        server_default=UserGroup.FREE.value,
    )
    is_superadmin = Column(Boolean, default=False, nullable=False, server_default="false")
    onboarding_completed = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Связи
    subscriptions = relationship("Subscription", back_populates="user", cascade="all, delete-orphan")
    wb_accounts = relationship("WBAccount", back_populates="user", cascade="all, delete-orphan")
    shops = relationship("Shop", back_populates="user", cascade="all, delete-orphan")
    cost_prices = relationship("CostPrice", back_populates="user", cascade="all, delete-orphan")
    sales_data = relationship("SalesData", back_populates="user", cascade="all, delete-orphan")
    wb_advert_stats = relationship("WBAdvertStats", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    notification_logs = relationship("NotificationLog", back_populates="user", cascade="all, delete-orphan")
    sync_tasks = relationship("SyncTask", back_populates="user", cascade="all, delete-orphan")
    telegram_binding_codes = relationship("TelegramBindingCode", back_populates="user", cascade="all, delete-orphan")
    orders_data = relationship("OrderData", back_populates="user", cascade="all, delete-orphan")
    kpi_thresholds = relationship("KPIThresholds", cascade="all, delete-orphan", uselist=False)

    @property
    def has_staff_access(self):
        return getattr(self, "user_group") in {UserGroup.ADMIN, UserGroup.MODERATOR}

    @property
    def can_manage_users(self):
        return getattr(self, "user_group") == UserGroup.ADMIN

    @property
    def can_change_user_groups(self):
        return bool(getattr(self, "is_superadmin"))

    @property
    def telegram_connected(self) -> bool:
        return bool(getattr(self, "telegram_id"))
