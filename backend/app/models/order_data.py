from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey, Date, Index, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class OrderData(Base):
    """Модель данных о заказах из Wildberries (v1/supplier/orders)"""
    __tablename__ = "orders_data"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    wb_account_id = Column(Integer, ForeignKey("wb_accounts.id"), nullable=False, index=True)
    
    date = Column(DateTime, nullable=False, index=True)  # Дата и время заказа
    last_change_date = Column(DateTime, nullable=True)
    
    nm_id = Column(String, nullable=False, index=True)
    sku = Column(String, nullable=True, index=True)
    
    warehouse_name = Column(String, nullable=True)
    warehouse_type = Column(String, nullable=True)
    
    total_price = Column(Numeric(10, 2), nullable=False)  # Цена до скидок
    discount_percent = Column(Integer, default=0)
    price_with_disc = Column(Numeric(10, 2), nullable=False)  # Цена после скидки продавца
    finished_price = Column(Numeric(10, 2), nullable=False)  # Фактическая цена для покупателя (с учетом СПП)
    
    is_cancel = Column(Boolean, default=False, index=True)
    cancel_date = Column(DateTime, nullable=True)
    
    order_id = Column(String, nullable=True, index=True)  # gNumber или другой ID заказа
    srid = Column(String, nullable=True, index=True)    # Srid транзакции
    
    category = Column(String, nullable=True, index=True)
    subject = Column(String, nullable=True)
    brand = Column(String, nullable=True)
    
    region_name = Column(String, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Индексы
    __table_args__ = (
        Index('idx_order_user_date', 'user_id', 'date'),
        Index('idx_order_srid', 'srid'),
        Index('idx_order_nm_id', 'nm_id'),
    )

    user = relationship("User", back_populates="orders_data")
    wb_account = relationship("WBAccount")
