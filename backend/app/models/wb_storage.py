"""
Модель данных о хранении товаров на Wildberries
Данные из /api/v1/supplier/report/paid_storage
"""
from sqlalchemy import Column, Integer, String, Numeric, Date, DateTime, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class WBStorage(Base):
    __tablename__ = "wb_storage"

    id = Column(Integer, primary_key=True, index=True)
    shop_id = Column(Integer, ForeignKey("shops.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    nm_id = Column(String, nullable=False, index=True)  # Артикул WB
    warehouse_name = Column(String, nullable=False)  # Название склада
    amount = Column(Numeric(10, 2), nullable=False)  # Сумма за хранение
    
    # Метаданные
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Связи
    shop = relationship("Shop", back_populates="storage_reports")

    # Уникальность по (date, nm_id, warehouse_name, shop_id)
    __table_args__ = (
        UniqueConstraint('date', 'nm_id', 'warehouse_name', 'shop_id', name='uq_storage_date_nm_warehouse_shop'),
        Index('idx_shop_date', 'shop_id', 'date'),
        Index('idx_shop_nm_id', 'shop_id', 'nm_id'),
    )

