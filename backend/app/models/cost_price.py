"""
Модель себестоимости товаров
"""
from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class CostPrice(Base):
    __tablename__ = "cost_prices"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    sku = Column(String, nullable=False, index=True)  # Артикул продавца
    cost_price = Column(Numeric(10, 2), nullable=False)  # Себестоимость
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Уникальность по user_id + sku
    __table_args__ = (UniqueConstraint('user_id', 'sku', name='_user_sku_uc'),)

    # Связи
    user = relationship("User", back_populates="cost_prices")

