"""
Model for tracking Wildberries API sync logs

Журнал синхронизации для отслеживания:
- Каждого обращения к API WB
- Статуса синхронизации по эндпоинтам
- Количества записей
- Ошибок
"""
from sqlalchemy import Column, Integer, String, DateTime, Date, Text, ForeignKey, Index, func
from sqlalchemy.orm import relationship
from app.database import Base


class SyncLog(Base):
    """
    Журнал синхронизации с WB API
    
    Отслеживает историю обращений к API для каждого аккаунта.
    Используется для:
    - Определения последней успешной синхронизации
    - Отладки проблем с API
    - Мониторинга качества данных
    """
    __tablename__ = "sync_logs"

    id = Column(Integer, primary_key=True, index=True)
    wb_account_id = Column(Integer, ForeignKey("wb_accounts.id"), nullable=False, index=True)
    
    # Тип эндпоинта
    endpoint = Column(String(50), nullable=False)  # report_detail, orders, returns, stocks
    
    # Период синхронизации
    date_from = Column(Date, nullable=True)
    date_to = Column(Date, nullable=True)
    
    # Статус
    status = Column(String(20), nullable=False, default="pending")  # pending, running, success, failed, partial
    
    # Статистика
    records_fetched = Column(Integer, default=0)  # Получено из API
    records_created = Column(Integer, default=0)  # Создано новых записей
    records_updated = Column(Integer, default=0)  # Обновлено существующих
    records_skipped = Column(Integer, default=0)  # Пропущено (дубликаты)
    
    # Ошибки
    error_message = Column(Text, nullable=True)
    error_code = Column(String(50), nullable=True)  # HTTP код или внутренний код ошибки
    
    # Метаданные API ответа
    api_response_time_ms = Column(Integer, nullable=True)  # Время ответа API в мс
    rate_limit_remaining = Column(Integer, nullable=True)  # Оставшийся лимит запросов
    
    # Временные метки
    created_at = Column(DateTime, server_default=func.now())
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Связи
    wb_account = relationship("WBAccount", foreign_keys=[wb_account_id], back_populates="sync_logs")
    
    # Индексы для быстрого поиска
    __table_args__ = (
        Index('idx_sync_log_account_endpoint', 'wb_account_id', 'endpoint'),
        Index('idx_sync_log_status', 'status'),
        Index('idx_sync_log_created', 'created_at'),
    )
    
    def __repr__(self):
        return f"<SyncLog(id={self.id}, endpoint={self.endpoint}, status={self.status})>"
    
    @property
    def duration_seconds(self) -> float:
        """Длительность синхронизации в секундах"""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return 0.0
    
    @property
    def total_processed(self) -> int:
        """Общее количество обработанных записей"""
        return self.records_created + self.records_updated + self.records_skipped
