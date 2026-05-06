"""
Сервис синхронизации данных из Wildberries
"""
from sqlalchemy.orm import Session
from datetime import date, timedelta
from typing import Optional
from app.models.wb_account import WBAccount
from app.services.wb_sync_service import WBSyncService


class SyncService:
    """Сервис для синхронизации данных из Wildberries"""

    @staticmethod
    async def sync_sales_data(
        db: Session,
        wb_account: WBAccount,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None
    ) -> int:
        """
        Синхронизация данных о продажах
        
        Args:
            db: Сессия БД
            wb_account: Аккаунт WB
            date_from: Дата начала (если None, то последние 30 дней)
            date_to: Дата окончания (если None, то сегодня)
            
        Returns:
            Количество синхронизированных записей
        """
        if date_to is None:
            date_to = date.today().isoformat()
        if date_from is None:
            date_from = (date.today() - timedelta(days=30)).isoformat()

        return await WBSyncService.sync_sales_data(
            db,
            wb_account.id,
            date.fromisoformat(date_from),
            date.fromisoformat(date_to),
        )
