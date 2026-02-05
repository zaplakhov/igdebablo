"""
Модель пользователя
"""
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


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


