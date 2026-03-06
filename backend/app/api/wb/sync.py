"""
API роуты для синхронизации данных Wildberries с идемпотентностью
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import date

from app.database import get_db
from app.models.user import User
from app.models.sync_task import SyncTask
from app.models.wb_account import WBAccount
from app.api.dependencies import get_current_active_user
from app.schemas.wb import SyncTaskResponse
from app.services.idempotency_store import IdempotencyStore
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/sync-tasks/{task_id}", response_model=SyncTaskResponse)
async def get_sync_task_status(
    task_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение статуса задачи синхронизации"""
    task = db.query(SyncTask).filter(
        SyncTask.id == task_id,
        SyncTask.user_id == current_user.id
    ).first()

    if not task:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Задача не найдена"
        )

    return task


@router.get("/sync-tasks", response_model=list[SyncTaskResponse])
async def get_sync_tasks(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение всех задач синхронизации пользователя"""
    tasks = db.query(SyncTask).filter(
        SyncTask.user_id == current_user.id
    ).order_by(SyncTask.created_at.desc()).limit(10).all()

    return tasks


@router.post("/sync/incremental")
async def trigger_incremental_sync(
    wb_account_id: Optional[int] = Query(None),
    date_from: Optional[date] = Query(None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Триггер инкрементного обновления данных с проверкой идемпотентности"""
    from app.tasks.wb_incremental_sync import sync_wb_incremental
    from app.repositories.wb_repository import WBRepository

    accounts_to_sync = []
    if wb_account_id:
        account = WBRepository.get_account_for_user(db, current_user.id, wb_account_id)
        if not account:
            from fastapi import HTTPException, status
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Аккаунт WB не найден"
            )
        accounts_to_sync.append(account)
    else:
        accounts_to_sync = WBRepository.get_accounts_for_user(db, current_user.id)

    tasks = []
    skipped = []
    for account in accounts_to_sync:
        # Определяем период для проверки идемпотентности
        sync_date_from = date_from
        sync_date_to = date.today()

        if not sync_date_from:
            # Если дата не указана, используем дату последней синхронизации или 7 дней назад
            from app.models.sales_data import SalesData
            last_sale = db.query(SalesData).filter(
                SalesData.wb_account_id == account.id
            ).order_by(SalesData.sale_dt.desc()).first()

            if last_sale:
                from datetime import timedelta
                sync_date_from = last_sale.sale_dt + timedelta(days=1)
            else:
                from datetime import timedelta
                sync_date_from = date.today() - timedelta(days=7)

        # Проверка идемпотентности
        task_type = "incremental"
        is_duplicate, existing_record = IdempotencyStore.check_duplicate_operation(
            db, task_type, account.id, sync_date_from, sync_date_to
        )

        if is_duplicate:
            logger.info(
                f"Операция уже выполнена для аккаунта {account.id}, "
                f"пропускаем (idempotency key: {existing_record.idempotency_key[:20]}...)"
            )
            skipped.append({
                "wb_account_id": account.id,
                "reason": "already_completed" if existing_record.status == "completed" else "in_progress",
                "existing_task": existing_record.idempotency_key[:20] + "..."
            })
            continue

        sync_task = WBRepository.create_sync_task(
            db, current_user.id, account.id, "incremental"
        )

        try:
            sync_wb_incremental.delay(sync_task.id, account.id, date_from)
            tasks.append({
                "wb_account_id": account.id,
                "task_id": sync_task.id
            })
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Не удалось запустить задачу Celery: {e}")

    response = {
        "message": f"Запущена инкрементная синхронизация для {len(accounts_to_sync)} аккаунтов",
        "tasks": tasks,
        "date_from": date_from.isoformat() if date_from else "auto"
    }

    if skipped:
        response["skipped"] = skipped
        response["message"] += f", пропущено {len(skipped)} (идемпотентность)"

    return response
