"""
Модель детализации продаж из Wildberries (Еженедельный отчет)
Данные забираются методом /api/v1/supplier/reportDetailByPeriod
"""
from sqlalchemy import Column, Integer, String, Numeric, Date, DateTime, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class WBSalesReport(Base):
    __tablename__ = "wb_sales_report"

    # Составной первичный ключ
    rrd_id = Column(String, primary_key=True, nullable=False)  # Уникальный ID строки от WB
    shop_id = Column(Integer, ForeignKey("shops.id"), primary_key=True, nullable=False, index=True)
    
    # Основные поля из API
    realizationreport_id = Column(String, nullable=True, index=True)
    date_from = Column(Date, nullable=False, index=True)
    date_to = Column(Date, nullable=False, index=True)
    nm_id = Column(String, nullable=False, index=True)  # Артикул WB
    sa_name = Column(String, nullable=True, index=True)  # Vendor code
    barcode = Column(String, nullable=True)
    doc_type_name = Column(String, nullable=True, index=True)  # Тип: продажа/возврат
    
    # Финансовые поля
    retail_amount = Column(Numeric(10, 2), nullable=False)  # Сумма заказов
    ppvz_for_pay = Column(Numeric(10, 2), nullable=False)  # К перечислению
    delivery_rub = Column(Numeric(10, 2), nullable=False)  # Логистика
    penalty = Column(Numeric(10, 2), nullable=False, default=0)  # Штрафы
    commission_percent = Column(Numeric(5, 2), nullable=True)  # Процент комиссии
    
    # Метаданные
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Связи
    shop = relationship("Shop", back_populates="sales_reports")

    # Индексы для оптимизации запросов
    __table_args__ = (
        Index('idx_shop_date', 'shop_id', 'date_from', 'date_to'),
        Index('idx_shop_nm_id', 'shop_id', 'nm_id'),
        Index('idx_doc_type', 'shop_id', 'doc_type_name'),
    )

