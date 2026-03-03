# backend/app/repositories/wb_repository.py

from sqlalchemy.orm import Session
from app.models.wb_account import WBAccount
from app.models.sync_task import SyncTask
from typing import List, Optional


class WBRepository:
    """Репозиторий для WBAccount и SyncTask."""

    @staticmethod
    def get_account_for_user(db: Session, user_id: int, account_id: int) -> WBAccount | None:
        """Получить аккаунт WB по ID пользователя и ID аккаунта."""
        return db.query(WBAccount).filter(
            WBAccount.user_id == user_id,
            WBAccount.id == account_id,
        ).first()

    @staticmethod
    def get_account_by_id(db: Session, account_id: int) -> WBAccount | None:
        """Получить аккаунт WB по ID."""
        return db.query(WBAccount).filter(WBAccount.id == account_id).first()

    @staticmethod
    def get_accounts_for_user(db: Session, user_id: int, account_id: Optional[int] = None) -> List[WBAccount]:
        """Получить список аккаунтов WB пользователя."""
        query = db.query(WBAccount).filter(WBAccount.user_id == user_id)
        if account_id:
            query = query.filter(WBAccount.id == account_id)
        return query.all()

    @staticmethod
    def create_sync_task(db: Session, user_id: int, account_id: int, task_type: str) -> SyncTask:
        """Создать задачу синхронизации."""
        task = SyncTask(user_id=user_id, wb_account_id=account_id, task_type=task_type, status="pending")
        db.add(task)
        db.commit()
        db.refresh(task)
        return task
