"""
Celery задача для периодической синхронизации Wildberries
"""
from celery import shared_task
from datetime import date, datetime
from sqlalchemy.orm import Session
import logging
import asyncio

from app.database import SessionLocal
from app.models.wb_account import WBAccount
from app.models.sales_data import SalesData
from app.services.wb_service import WBService

logger = logging.getLogger(__name__)


def get_sync_db() -> Session:
    """Получение сессии БД для Celery задачи"""
    return SessionLocal()


@shared_task
def sync_wb_period(task_id: int, wb_account_id: int, date_from: date, date_to: date):
    """
    Синхронизация данных за конкретный период

    Args:
        task_id: ID задачи синхронизации
        wb_account_id: ID аккаунта WB
        date_from: Дата начала периода
        date_to: Дата окончания периода
    """
    logger.info(f"[sync_wb_period] Начало синхронизации периода {date_from} - {date_to}")

    db = get_sync_db()
    try:
        # Синхронизируем данные
        count = asyncio.run(WBService.sync_sales_data(
            db, wb_account_id, date_from, date_to
        ))

        logger.info(f"[sync_wb_period] Синхронизация завершена. Загружено {count} записей")

        # Автоматическая проверка данных после загрузки
        sales_data = db.query(SalesData).filter(
            SalesData.wb_account_id == wb_account_id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to
        ).all()

        logger.info(f"[sync_wb_period] Проверка: всего записей в БД за период = {len(sales_data)}")

        # Проверяем классификацию
        unclassified = [s for s in sales_data if not s.operation_type or s.operation_type == "other"]
        if unclassified:
            logger.warning(f"[sync_wb_period] Неклассифицированные записи: {len(unclassified)}")
            for s in unclassified[:5]:
                logger.warning(f"  - nm_id={s.nm_id}, payment_reason={s.payment_reason}")

    except Exception as e:
        logger.error(f"[sync_wb_period] Ошибка при синхронизации: {e}", exc_info=True)
        db.rollback()
        raise
    finally:
        db.close()
