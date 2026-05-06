"""
Модель данных о рекламной статистике из Wildberries Adv API
"""
from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey, Date, Index, BigInteger
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class WBAdvertStats(Base):
    __tablename__ = "wb_advert_stats"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    wb_account_id = Column(Integer, ForeignKey("wb_accounts.id"), nullable=False, index=True)
    
    # Данные о рекламной кампании
    advert_id = Column(BigInteger, nullable=True, index=True)  # ID рекламной кампании
    campaign_name = Column(String(255), nullable=True)  # Название кампании
    
    # Данные о расходе
    date = Column(Date, nullable=False, index=True)  # Дата расхода
    nm_id = Column(BigInteger, nullable=True, index=True)  # Артикул (SKU), nullable для общих расходов
    
    # Статистика
    views = Column(Integer, default=0)  # Просмотры
    clicks = Column(Integer, default=0)  # Клики
    ctr = Column(Numeric(10, 4), nullable=True)  # CTR (Click-Through Rate)
    spend = Column(Numeric(10, 2), nullable=False, default=0)  # Расход в рублях
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Индексы для оптимизации запросов
    __table_args__ = (
        # Уникальный индекс для предотвращения дублей
        Index('idx_adv_unique', 'advert_id', 'date', 'nm_id', 'user_id', 'wb_account_id', unique=True),
        # Индекс для быстрого JOIN с продажами по nm_id и дате
        Index('idx_adv_nm_date', 'nm_id', 'date'),
        # Индекс для фильтрации по пользователю и дате
        Index('idx_adv_user_date', 'user_id', 'date'),
        # Индекс для фильтрации по аккаунту WB и дате
        Index('idx_adv_wb_account_date', 'wb_account_id', 'date'),
    )

    # Связи
    user = relationship("User", back_populates="wb_advert_stats")
    wb_account = relationship("WBAccount", back_populates="wb_advert_stats")
