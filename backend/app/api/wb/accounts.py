"""
API роуты для управления аккаунтами Wildberries
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional
from datetime import date, timedelta

from app.database import get_db
from app.models.user import User
from app.api.dependencies import get_current_active_user
from app.schemas.wb import (
    WBAccountCreate,
    WBAccountResponse,
    WBAccountCreateResponse,
)
from app.services.wb_service import WBService
from app.models.wb_account import WBAccount
from app.models.sync_task import SyncTask

router = APIRouter()


@router.post("/accounts", response_model=WBAccountCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_wb_account_with_sync(
    account_data: WBAccountCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Создание аккаунта WB с bootstrap-срезом и фоновым full-history."""
    from app.tasks.wb_history_sync import sync_wb_full_history
    from app.tasks.wb_incremental_sync import sync_wb_incremental
    from app.repositories.wb_repository import WBRepository

    wb_account = await WBService.create_account(
        db, current_user.id, account_data.api_key, account_data.seller_id
    )

    bootstrap_task = WBRepository.create_sync_task(
        db, current_user.id, wb_account.id, "bootstrap"
    )

    full_history_task = WBRepository.create_sync_task(
        db, current_user.id, wb_account.id, "full_history"
    )

    try:
        bootstrap_from = account_data.date_from or (date.today() - timedelta(days=60))
        sync_wb_incremental.delay(bootstrap_task.id, wb_account.id, bootstrap_from)

        date_from_str = account_data.date_from.isoformat() if account_data.date_from else None
        sync_wb_full_history.apply_async(args=[full_history_task.id, wb_account.id, date_from_str], countdown=900)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Не удалось запустить задачу Celery (возможно Redis не запущен): {e}")

    return WBAccountCreateResponse(
        account=wb_account,
        sync_task_id=bootstrap_task.id
    )


@router.get("/accounts", response_model=list[WBAccountResponse])
async def get_wb_accounts(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение списка подключенных аккаунтов WB"""
    from app.repositories.wb_repository import WBRepository
    return WBRepository.get_accounts_for_user(db, current_user.id)


@router.delete("/accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_wb_account(
    account_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Отключение аккаунта WB"""
    WBService.delete_account(db, current_user.id, account_id)
    return None
