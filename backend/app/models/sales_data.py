"""
Модель данных о продажах из Wildberries
"""
from sqlalchemy import Boolean, Column, Integer, String, Numeric, DateTime, ForeignKey, Date, Index, UniqueConstraint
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
    delivery_service = Column(Numeric(10, 2), default=0)  # Доставка из Finance API
    paid_acceptance = Column(Numeric(10, 2), default=0)  # Платная приемка из Finance API
    storage_fee = Column(Numeric(10, 2), default=0)  # Хранение на складе WB
    deduction = Column(Numeric(10, 2), default=0)  # Удержания из Finance API
    penalty = Column(Numeric(10, 2), default=0)  # Штрафы
    acquiring_fee = Column(Numeric(10, 2), default=0)  # Эквайринг (платежная комиссия)
    advertising = Column(Numeric(10, 2), default=0)  # Реклама (промо-акции, доп. услуги)
    additional_payment = Column(Numeric(10, 2), default=0)  # Доплаты/компенсации из Finance API
    cashback_commission_change = Column(Numeric(10, 2), default=0)  # Компенсация скидки по программе лояльности (появилось 20.09.2025)
    retail_amount = Column(Numeric(10, 2), default=0)  # Сумма строки отчета WB
    cost_price = Column(Numeric(10, 2), nullable=True)  # Себестоимость
    profit = Column(Numeric(10, 2), nullable=True)  # Прибыль (вычисляется)
    roi = Column(Numeric(10, 2), nullable=True)  # ROI в процентах (вычисляется) - может быть больше 1000%
    margin = Column(Numeric(10, 2), nullable=True)  # Маржа в процентах (вычисляется)
    category = Column(String, nullable=True, index=True)  # Категория товара
    brand = Column(String, nullable=True)  # Бренд товара
    delivery_type = Column(String, nullable=True, index=True)  # Эвристический сегмент исполнения: FBO или FBS

    # Новые поля для классификации операций из WB API
    payment_reason = Column(String, nullable=True, index=True)  # Обоснование для оплаты
    document_type = Column(String, nullable=True)  # Тип документа (Продажа/Возврат)
    return_quantity = Column(Integer, default=0)  # Количество возврата
    srid = Column(String, nullable=True, index=True)  # Srid - идентификатор транзакции
    supply_number = Column(String, nullable=True)  # Номер поставки
    for_pay_amount = Column(Numeric(10, 2), default=0)  # К перечислению Продавцу за реализованный Товар
    expense_types = Column(String, nullable=True)  # Виды логистики, штрафов и корректировок ВВ

    # Тип операции для быстрой фильтрации
    operation_type = Column(String, index=True)  # sale, return, logistics_delivery, etc.
    wb_rrd_id = Column(String, nullable=True, index=True)  # Уникальный ID строки финансового отчета WB
    raw_operation_name = Column(String, nullable=True)  # Исходный sellerOperName/supplier_oper_name
    raw_doc_type = Column(String, nullable=True)  # Исходный docTypeName/doc_type_name
    source_api = Column(String, nullable=True, index=True)  # finance_v1_sales_reports_detailed, legacy, etc.
    classification_confidence = Column(Numeric(5, 2), default=0)
    classification_reason = Column(String, nullable=True)
    is_pnl_included = Column(Boolean, default=True, nullable=False)
    needs_classification_review = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Индексы для оптимизации запросов
    __table_args__ = (
        Index('idx_user_date', 'user_id', 'sale_dt'),
        Index('idx_user_category', 'user_id', 'category'),
        Index('idx_user_sku', 'user_id', 'sku'),
        Index('idx_user_delivery_type', 'user_id', 'delivery_type'),
        # Новые индексы
        Index('idx_sales_srid', 'srid'),
        Index('idx_sales_payment_reason', 'payment_reason'),
        Index('idx_sales_operation_type', 'operation_type'),
        # Индексы для новых полей (добавлено для поддержки cashback_commission_change)
        Index('idx_sales_cashback_commission_change', 'cashback_commission_change'),
        # Композитный индекс для поиска дубликатов и корректировок
        Index('idx_sales_user_srid', 'user_id', 'srid'),
        Index('idx_sales_user_date_type', 'user_id', 'sale_dt', 'operation_type'),
        Index('idx_sales_account_wb_rrd_id', 'wb_account_id', 'wb_rrd_id'),
        UniqueConstraint('wb_account_id', 'wb_rrd_id', name='uq_sales_account_wb_rrd_id'),
    )

    # Связи
    user = relationship("User", back_populates="sales_data")
    wb_account = relationship("WBAccount", back_populates="sales_data")
