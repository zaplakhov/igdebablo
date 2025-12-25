"""
Модель для отслеживания задач синхронизации Wildberries
"""
from sqlalchemy import Column, Integer, String, DateTime, Date, Text, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class SyncTask(Base):
    __tablename__ = "sync_tasks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    wb_account_id = Column(Integer, ForeignKey("wb_accounts.id"), nullable=False, index=True)

    task_type = Column(String, nullable=False)
    status = Column(String, nullable=False, default="pending")

    progress = Column(Integer, default=0)
    message = Column(String, nullable=True)

    date_from = Column(Date, nullable=True)
    date_to = Column(Date, nullable=True)

    total_records = Column(Integer, default=0)
    records_imported = Column(Integer, default=0)

    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)

    created_at = Column(DateTime, server_default=func.now())
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, onupdate=func.now())

    user = relationship("User")
    wb_account = relationship("WBAccount")
