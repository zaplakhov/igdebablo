"""
Модель данных о продажах из Wildberries
"""
from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey, Date, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class SalesData(Base):
    __tablename__ = "sales_data"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    wb_account_id = Column(Integer, ForeignKey("wb_accounts.id"), nullable=False, index=True)
    nm_id = Column(String, nullable=False, index=True)  # Номенклатура WB
    sku = Column(String, nullable=True, index=True)  # Артикул продавца
    sale_dt = Column(Date, nullable=False, index=True)  # Дата продажи
    price = Column(Numeric(10, 2), nullable=False)  # Цена продажи
    quantity = Column(Integer, default=1, nullable=False)  # Количество
    commission = Column(Numeric(10, 2), nullable=False)  # Комиссия маркетплейса
    logistics = Column(Numeric(10, 2), nullable=False)  # Логистика
    delivery_rub = Column(Numeric(10, 2), default=0)  # Стоимость доставки
    storage_fee = Column(Numeric(10, 2), default=0)  # Хранение на складе WB
    penalty = Column(Numeric(10, 2), default=0)  # Штрафы
    acquiring_fee = Column(Numeric(10, 2), default=0)  # Эквайринг (платежная комиссия)
    advertising = Column(Numeric(10, 2), default=0)  # Реклама (промо-акции, доп. услуги)
    cost_price = Column(Numeric(10, 2), nullable=True)  # Себестоимость
    profit = Column(Numeric(10, 2), nullable=True)  # Прибыль (вычисляется)
    roi = Column(Numeric(10, 2), nullable=True)  # ROI в процентах (вычисляется) - может быть больше 1000%
    margin = Column(Numeric(10, 2), nullable=True)  # Маржа в процентах (вычисляется)
    category = Column(String, nullable=True, index=True)  # Категория товара
    brand = Column(String, nullable=True)  # Бренд товара
    delivery_type = Column(String, nullable=True, index=True)  # Тип доставки: FBO или FBS
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Индексы для оптимизации запросов
    __table_args__ = (
        Index('idx_user_date', 'user_id', 'sale_dt'),
        Index('idx_user_category', 'user_id', 'category'),
        Index('idx_user_sku', 'user_id', 'sku'),
        Index('idx_user_delivery_type', 'user_id', 'delivery_type'),
    )

    # Связи
    user = relationship("User", back_populates="sales_data")
    wb_account = relationship("WBAccount", back_populates="sales_data")

