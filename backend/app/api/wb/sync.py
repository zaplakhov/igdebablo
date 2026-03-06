"""
API роуты для синхронизации данных Wildberries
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
    """Триггер инкрементного обновления данных"""
    from app.tasks.wb_incremental_sync import sync_wb_incremental

    accounts_to_sync = []
    if wb_account_id:
        account = db.query(WBAccount).filter(
            WBAccount.id == wb_account_id,
            WBAccount.user_id == current_user.id
        ).first()
        if not account:
            from fastapi import HTTPException, status
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Аккаунт WB не найден"
            )
        accounts_to_sync.append(account)
    else:
        accounts_to_sync = db.query(WBAccount).filter(
            WBAccount.user_id == current_user.id
        ).all()

    tasks = []
    for account in accounts_to_sync:
        sync_task = SyncTask(
            user_id=current_user.id,
            wb_account_id=account.id,
            task_type="incremental",
            status="pending",
        )
        db.add(sync_task)
        db.commit()
        db.refresh(sync_task)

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

    return {
        "message": f"Запущена инкрементная синхронизация для {len(accounts_to_sync)} аккаунтов",
        "tasks": tasks,
        "date_from": date_from.isoformat() if date_from else "auto"
    }
