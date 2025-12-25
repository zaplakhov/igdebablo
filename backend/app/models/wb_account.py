"""
Модель аккаунта Wildberries
"""
from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class WBAccount(Base):
    __tablename__ = "wb_accounts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    api_key = Column(String, nullable=False)  # API токен WB
    seller_id = Column(String, nullable=True)  # ID продавца WB
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_sync_at = Column(DateTime(timezone=True), nullable=True)  # Последняя синхронизация

    # Связи
    user = relationship("User", back_populates="wb_accounts")
    sales_data = relationship("SalesData", back_populates="wb_account")

