"""
Модель для хранения записей идемпотентности sync операций

Используется для предотвращения дублирования при повторных запусках
и хранения результатов выполнения операций.
"""
from sqlalchemy import Column, Integer, String, DateTime, Date, Text, JSON, func, Index, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class IdempotencyRecord(Base):
    """
    Запись идемпотентности для sync операции

    Хранит результаты выполнения операции по уникальному ключу,
    что позволяет избежать дублирования при повторных запусках.
    """
    __tablename__ = "idempotency_records"

    id = Column(Integer, primary_key=True, index=True)

    # Уникальный идентификатор операции (idempotency key)
    # Формат: {task_type}:{wb_account_id}:{date_from}:{date_to}
    idempotency_key = Column(String(255), nullable=False, index=True, unique=True)

    # Тип задачи (full_history, incremental, period)
    task_type = Column(String(50), nullable=False, index=True)

    # ID аккаунта WB
    wb_account_id = Column(Integer, nullable=False, index=True)

    # Период синхронизации
    date_from = Column(Date, nullable=False, index=True)
    date_to = Column(Date, nullable=False, index=True)

    # Статус выполнения
    status = Column(String(50), nullable=False, index=True)  # pending, in_progress, completed, failed

    # Результаты выполнения
    result = Column(JSON, nullable=True)

    # Метаданные для статистики
    records_processed = Column(Integer, default=0)
    records_imported = Column(Integer, default=0)

    # Информация об ошибке
    error_message = Column(Text, nullable=True)

    # Метки времени
    started_at = Column(DateTime, nullable=True, index=True)
    completed_at = Column(DateTime, nullable=True, index=True)
    expires_at = Column(DateTime, nullable=True, index=True)  # Время истечения записи

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())

    # Уникальное ограничение для предотвращения дублей
    __table_args__ = (
        UniqueConstraint('task_type', 'wb_account_id', 'date_from', 'date_to',
                        name='uq_idempotency_operation'),
        Index('ix_idempotency_records_expires_at', 'expires_at'),
    )
