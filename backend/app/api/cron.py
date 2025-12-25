"""
API роуты для cron задач (защищенные секретным ключом)
"""
from fastapi import APIRouter, HTTPException, status, Header
from app.services.cron_service import CronService
from app.config import settings

router = APIRouter()

# Секретный ключ для защиты cron endpoints
CRON_SECRET = settings.TELEGRAM_WEBHOOK_SECRET or "cron-secret-key-change-in-production"


@router.post("/sync")
async def cron_sync_all(
    x_cron_secret: str = Header(..., alias="X-Cron-Secret")
):
    """Cron endpoint для синхронизации всех аккаунтов"""
    if x_cron_secret != CRON_SECRET:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный секретный ключ"
        )

    await CronService.sync_all_accounts()
    return {"message": "Синхронизация завершена"}


@router.post("/check-alerts")
async def cron_check_alerts(
    x_cron_secret: str = Header(..., alias="X-Cron-Secret")
):
    """Cron endpoint для проверки алертов"""
    if x_cron_secret != CRON_SECRET:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный секретный ключ"
        )

    await CronService.check_all_alerts()
    return {"message": "Проверка алертов завершена"}


@router.post("/update-subscriptions")
async def cron_update_subscriptions(
    x_cron_secret: str = Header(..., alias="X-Cron-Secret")
):
    """Cron endpoint для обновления статусов подписок"""
    if x_cron_secret != CRON_SECRET:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный секретный ключ"
        )

    await CronService.update_subscription_statuses()
    return {"message": "Обновление подписок завершено"}

