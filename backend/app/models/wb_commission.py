"""
Модель комиссий Wildberries
"""
from sqlalchemy import Column, Integer, String, Numeric, DateTime, Boolean
from sqlalchemy.sql import func
from app.database import Base


class WBCommission(Base):
    __tablename__ = "wb_commissions"

    id = Column(Integer, primary_key=True, index=True)
    category_name = Column(String, nullable=False, index=True)
    category_id = Column(String, nullable=True, index=True)
    commission_rate = Column(Numeric(5, 2), nullable=False)  # Процент комиссии
    min_commission = Column(Numeric(10, 2), nullable=True)  # Минимальная комиссия
    max_commission = Column(Numeric(10, 2), nullable=True)  # Максимальная комиссия
    is_active = Column(Boolean, nullable=False, default=True)
    effective_from = Column(DateTime(timezone=True), nullable=True)  # Дата начала действия
    effective_to = Column(DateTime(timezone=True), nullable=True)  # Дата окончания действия
    notes = Column(String, nullable=True)  # Примечания
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


