"""
API роуты для управления аккаунтами Wildberries
"""
import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.api.dependencies import get_current_active_user
from app.schemas.wb import (
    WBAccountCreate,
    WBAccountResponse,
    WBAccountCreateResponse,
)
from app.services.wb_accounts_service import WBAccountsService

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/accounts", response_model=WBAccountCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_wb_account_with_sync(
    account_data: WBAccountCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Создание аккаунта WB с немедленным запуском полной синхронизации."""
    from app.tasks.wb_history_sync import sync_wb_full_history
    from app.repositories.wb_repository import WBRepository

    wb_account = await WBAccountsService.create_account_v2(
        db, current_user.id, account_data.api_key, account_data.seller_id
    )

    full_history_task = WBRepository.create_sync_task(
        db, current_user.id, wb_account.id, "full_history"
    )

    try:
        date_from_str = account_data.date_from.isoformat() if account_data.date_from else None
        sync_wb_full_history.delay(full_history_task.id, wb_account.id, date_from_str)
    except Exception as e:
        full_history_task.status = "failed"
        full_history_task.error_message = f"Не удалось запустить задачу Celery: {e}"
        full_history_task.message = "Ошибка запуска фоновой синхронизации"
        db.commit()
        logger.warning("Не удалось запустить задачу Celery: %s", e, exc_info=True)

    return WBAccountCreateResponse(
        account=wb_account,
        sync_task_id=full_history_task.id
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
    WBAccountsService.delete_account(db, current_user.id, account_id)
    return None
