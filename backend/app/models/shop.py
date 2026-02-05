"""
Модель магазина пользователя (замена WBAccount)
"""
from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Shop(Base):
    __tablename__ = "shops"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)  # Название магазина
    api_key = Column(String, nullable=False)  # Token Статистики WB (зашифрован)
    is_active = Column(Boolean, default=True, nullable=False)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)  # Последняя синхронизация
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Связи
    user = relationship("User", back_populates="shops")
    sales_reports = relationship("WBSalesReport", back_populates="shop", cascade="all, delete-orphan")
    storage_reports = relationship("WBStorage", back_populates="shop", cascade="all, delete-orphan")




