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
from app.tasks.wb_incremental_sync import _get_seller_cooldown_seconds
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


def _to_sync_task_response(task: SyncTask, db: Session) -> SyncTaskResponse:
    message = task.message or ""
    retry_in_seconds: int | None = None
    status_reason: str | None = None
    cooldown_until = None

    if "WB_COOLDOWN:" in message:
        try:
            marker = message.split("WB_COOLDOWN:", 1)[1].split(":", 1)[0]
            retry_in_seconds = max(int(marker), 1)
        except (ValueError, TypeError):
            retry_in_seconds = None
        if retry_in_seconds is not None:
            from datetime import datetime, timedelta

            cooldown_until = datetime.utcnow() + timedelta(seconds=retry_in_seconds)
            status_reason = "WB временно ограничил запросы. Повторим автоматически после cooldown."
            logger.info(
                "[sync_task_status] task_id=%s wb_account_id=%s retry_in_seconds=%s source=task_message_marker",
                task.id,
                task.wb_account_id,
                retry_in_seconds,
            )
    elif task.status == "pending":
        status_reason = "Задача ожидает свободный слот синхронизации."

    if retry_in_seconds is None:
        wb_account = db.query(WBAccount).filter(WBAccount.id == task.wb_account_id).first()
        if wb_account:
            seller_cooldown_seconds = _get_seller_cooldown_seconds(wb_account)
            if seller_cooldown_seconds:
                retry_in_seconds = seller_cooldown_seconds
                from datetime import datetime, timedelta

                cooldown_until = datetime.utcnow() + timedelta(seconds=retry_in_seconds)
                status_reason = "WB временно ограничил запросы. Повторим автоматически после cooldown."
                logger.info(
                    "[sync_task_status] task_id=%s wb_account_id=%s retry_in_seconds=%s source=redis_seller_cooldown_ttl",
                    task.id,
                    task.wb_account_id,
                    retry_in_seconds,
                )

    return SyncTaskResponse(
        id=task.id,
        wb_account_id=task.wb_account_id,
        status=task.status,
        progress=task.progress,
        message=task.message,
        date_from=task.date_from,
        date_to=task.date_to,
        records_imported=task.records_imported,
        total_records=task.total_records,
        error_message=task.error_message,
        status_reason=status_reason,
        retry_in_seconds=retry_in_seconds,
        cooldown_until=cooldown_until,
    )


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

    return _to_sync_task_response(task, db)


@router.get("/sync-tasks", response_model=list[SyncTaskResponse])
async def get_sync_tasks(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Получение всех задач синхронизации пользователя"""
    tasks = db.query(SyncTask).filter(
        SyncTask.user_id == current_user.id
    ).order_by(SyncTask.created_at.desc()).limit(10).all()

    return [_to_sync_task_response(task, db) for task in tasks]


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
