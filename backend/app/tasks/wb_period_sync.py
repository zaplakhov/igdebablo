"""
Celery задача для периодической синхронизации Wildberries с идемпотентностью
"""
from celery import shared_task
from datetime import date, datetime
from sqlalchemy.orm import Session
import logging
import asyncio

from app.database import SessionLocal
from app.models.wb_account import WBAccount
from app.models.sales_data import SalesData
from app.models.cost_price import CostPrice
from app.models.sync_task import SyncTask
from app.services.advertising_sync_service import AdvertisingSyncService
from app.services.wb_sync_service import WBSyncService
from app.services.idempotency_store import IdempotencyStore
from app.services.distributed_lock import DistributedLock
from app.tasks.wb_incremental_sync import (
    DEFAULT_COOLDOWN_SECONDS,
    _get_seller_cooldown_seconds,
    _mark_task_pending_with_cooldown,
    _set_seller_cooldown_seconds,
)
from app.utils.cache import get_cache_client
from app.utils.timezone import app_now
from decimal import Decimal

logger = logging.getLogger(__name__)


def get_distributed_lock() -> DistributedLock:
    """Получение distributed lock с Redis"""
    redis_client = get_cache_client()
    if redis_client:
        return DistributedLock(redis_client)
    logger.warning("Redis клиент не доступен, distributed lock будет отключен")
    return None


def get_sync_db() -> Session:
    """Получение сессии БД для Celery задачи"""
    return SessionLocal()


@shared_task
def sync_wb_period(task_id: int, wb_account_id: int, date_from: date, date_to: date, force: bool = False):
    """
    Синхронизация данных за конкретный период с идемпотентностью

    Args:
        task_id: ID задачи синхронизации
        wb_account_id: ID аккаунта WB
        date_from: Дата начала периода
        date_to: Дата окончания периода
        force: Принудительно обновить уже завершенный период
    """
    logger.info(f"[sync_wb_period] Начало синхронизации периода {date_from} - {date_to}, force={force}")

    db = get_sync_db()
    lock = get_distributed_lock()
    lock_token = None
    idempotency_record = None
    wb_account = None
    sync_task = None

    try:
        if task_id:
            sync_task = db.query(SyncTask).filter(SyncTask.id == task_id).first()
            if sync_task:
                sync_task.status = "running"
                sync_task.progress = 0
                sync_task.date_from = date_from
                sync_task.date_to = date_to
                sync_task.error_message = None
                sync_task.message = f"Синхронизация WB за период {date_from} - {date_to}"
                sync_task.started_at = datetime.now()
                db.commit()

        wb_account = db.query(WBAccount).filter(WBAccount.id == wb_account_id).first()
        if not wb_account:
            logger.error(f"[sync_wb_period] Аккаунт не найден: {wb_account_id}")
            if sync_task:
                sync_task.status = "failed"
                sync_task.error_message = f"Аккаунт не найден: {wb_account_id}"
                sync_task.message = "Аккаунт Wildberries не найден"
                sync_task.completed_at = datetime.now()
                db.commit()
            return

        seller_cooldown_seconds = _get_seller_cooldown_seconds(wb_account)
        if seller_cooldown_seconds:
            logger.info(
                "[sync_wb_period] Seller-level cooldown активен для account_id=%s: %s сек.",
                wb_account_id,
                seller_cooldown_seconds,
            )
            if sync_task:
                _mark_task_pending_with_cooldown(sync_task, seller_cooldown_seconds)
                db.commit()
            return

        # Проверка идемпотентности
        task_type = "period"
        is_duplicate, existing_record = IdempotencyStore.check_duplicate_operation(
            db, task_type, wb_account_id, date_from, date_to
        )

        if is_duplicate:
            if existing_record.status == "completed":
                if force:
                    logger.info(f"[sync_wb_period] Операция уже выполнена, но force=True — обновляем заново")
                else:
                    logger.info(f"[sync_wb_period] Операция уже выполнена (идемпотентность)")
                    if sync_task:
                        sync_task.status = "completed"
                        sync_task.progress = 100
                        sync_task.records_imported = existing_record.records_imported
                        sync_task.total_records = existing_record.records_processed
                        sync_task.message = "Операция уже выполнена ранее"
                        sync_task.completed_at = datetime.now()
                        db.commit()
                    return
            elif existing_record.status == "in_progress":
                logger.info(f"[sync_wb_period] Операция уже выполняется другим процессом")
                if sync_task:
                    sync_task.status = "pending"
                    sync_task.message = "Операция уже выполняется другим процессом"
                    db.commit()
                return

        # Создаем запись идемпотентности
        idempotency_record, is_new = IdempotencyStore.get_or_create_record(
            db, task_type, wb_account_id, date_from, date_to
        )

        if not is_new and idempotency_record.status == "completed" and not force:
            logger.info(f"[sync_wb_period] Операция пропущена (идемпотентность)")
            if sync_task:
                sync_task.status = "completed"
                sync_task.progress = 100
                sync_task.records_imported = idempotency_record.records_imported
                sync_task.total_records = idempotency_record.records_processed
                sync_task.message = "Операция уже выполнена ранее"
                sync_task.completed_at = datetime.now()
                db.commit()
            return
        if not is_new and force:
            idempotency_record.status = "in_progress"
            idempotency_record.started_at = datetime.now()
            idempotency_record.completed_at = None
            idempotency_record.error_message = None
            db.commit()

        # Получаем distributed lock
        # Не допускаем параллельные sync-задачи одного аккаунта.
        lock_key = f"wb_sync:{wb_account_id}"
        if lock:
            try:
                lock_token = lock.acquire(
                    lock_key=lock_key,
                    ttl=7200,
                    timeout=30,
                    retry_delay=1
                )
                if not lock_token:
                    logger.warning(f"[sync_wb_period] Не удалось получить блокировку")
                    if sync_task:
                        sync_task.status = "pending"
                        sync_task.message = "Не удалось получить блокировку, синхронизация уже выполняется"
                        db.commit()
                    return
                logger.info(f"[sync_wb_period] Блокировка получена")
            except Exception as e:
                logger.warning(f"[sync_wb_period] Ошибка при получении блокировки: {e}")
        # Синхронизируем данные
        count = asyncio.run(WBSyncService.sync_sales_data(
            db, wb_account_id, date_from, date_to
        ))

        logger.info(f"[sync_wb_period] Синхронизация завершена. Загружено {count} записей")

        advertising_stats = {
            "campaigns_found": 0,
            "stats_records": 0,
            "records_saved": 0,
            "records_created": 0,
            "records_updated": 0,
            "records_deleted": 0,
            "total_advertising": Decimal(0),
        }
        try:
            logger.info(f"[sync_wb_period] Начало синхронизации рекламы за период {date_from} - {date_to}")
            advertising_stats = asyncio.run(
                AdvertisingSyncService.sync_advertising_expenses(
                    db=db,
                    wb_account=wb_account,
                    date_from=date_from,
                    date_to=date_to,
                )
            )
            logger.info(
                "[sync_wb_period] Реклама синхронизирована: кампаний=%s, записей=%s, сохранено=%s, сумма=%s",
                advertising_stats["campaigns_found"],
                advertising_stats["stats_records"],
                advertising_stats["records_saved"],
                advertising_stats["total_advertising"],
            )
        except Exception as e:
            logger.warning(f"[sync_wb_period] Ошибка при синхронизации рекламы (не критично): {e}", exc_info=True)
            db.rollback()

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

        # Применяем себестоимость к новым продажам за синхронизированный период
        try:
            logger.info(f"[sync_wb_period] Начало применения себестоимости к новым продажам за период {date_from} - {date_to}")
            
            # Получаем аккаунт для получения user_id
            if wb_account:
                # Получаем все себестоимости пользователя
                cost_prices = db.query(CostPrice).filter(
                    CostPrice.user_id == wb_account.user_id
                ).all()
                
                if cost_prices:
                    logger.info(f"[sync_wb_period] Найдено {len(cost_prices)} записей себестоимости для применения")
                    
                    # Применяем себестоимость только к продажам за период
                    updated_count = 0
                    for cp in cost_prices:
                        # Ищем продажи за период с данным SKU
                        sales_to_update = db.query(SalesData).filter(
                            SalesData.wb_account_id == wb_account_id,
                            SalesData.sale_dt >= date_from,
                            SalesData.sale_dt <= date_to,
                            ((SalesData.nm_id == cp.sku) | (SalesData.sku == cp.sku)),
                            (SalesData.cost_price.is_(None)) | (SalesData.cost_price == 0)
                        ).all()
                        
                        if sales_to_update:
                            for sale in sales_to_update:
                                sale.cost_price = cp.cost_price
                                # Пересчитываем прибыль, ROI и маржу с использованием Decimal для точности
                                quantity = abs(sale.quantity)
                                cost_price_decimal = Decimal(str(cp.cost_price))
                                total_cost = cost_price_decimal * quantity
                                total_revenue = Decimal(str(sale.price)) * quantity
                                total_expenses = (
                                    Decimal(str(sale.commission)) +
                                    Decimal(str(sale.logistics)) +
                                    Decimal(str(sale.storage_fee or 0)) +
                                    abs(Decimal(str(sale.penalty or 0))) +
                                    abs(Decimal(str(getattr(sale, "deduction", 0) or 0))) -
                                    Decimal(str(getattr(sale, "additional_payment", 0) or 0)) +
                                    Decimal(str(sale.acquiring_fee or 0)) +
                                    Decimal(str(sale.advertising or 0))
                                )
                                profit = total_revenue - total_cost - total_expenses
                                sale.profit = float(profit)
                                if total_cost > 0:
                                    sale.roi = float((profit / total_cost) * 100)
                                if total_revenue > 0:
                                    sale.margin = float((profit / total_revenue) * 100)
                                updated_count += 1
                    
                    db.commit()
                    logger.info(f"[sync_wb_period] Применена себестоимость к {updated_count} новым продажам за период")
                else:
                    logger.info(f"[sync_wb_period] Нет загруженной себестоимости для применения")
        except Exception as e:
            logger.warning(f"[sync_wb_period] Ошибка при применении себестоимости (не критично): {e}", exc_info=True)
            # Не прерываем процесс, если применение себестоимости не удалось

        # Обновляем запись идемпотентности
        IdempotencyStore.update_record_status(
            db, idempotency_record.idempotency_key,
            "completed",
            {
                "records_imported": count,
                "advertising": {
                    "campaigns_found": int(advertising_stats.get("campaigns_found") or 0),
                    "stats_records": int(advertising_stats.get("stats_records") or 0),
                    "records_saved": int(advertising_stats.get("records_saved") or 0),
                    "records_created": int(advertising_stats.get("records_created") or 0),
                    "records_updated": int(advertising_stats.get("records_updated") or 0),
                    "records_deleted": int(advertising_stats.get("records_deleted") or 0),
                    "total_advertising": str(advertising_stats.get("total_advertising") or 0),
                },
            },
            count,
            count
        )

        if sync_task:
            sync_task.status = "completed"
            sync_task.progress = 100
            sync_task.records_imported = count
            sync_task.total_records = count
            sync_task.error_message = None
            sync_task.message = (
                f"Синхронизация завершена. Загружено/обновлено строк: {count}; "
                f"реклама: {advertising_stats.get('records_saved') or 0} записей "
                f"(удалено старых {advertising_stats.get('records_deleted') or 0}, "
                f"создано {advertising_stats.get('records_created') or 0}, "
                f"обновлено {advertising_stats.get('records_updated') or 0})."
            )
            sync_task.completed_at = datetime.now()
            db.commit()

    except Exception as e:
        logger.error(f"[sync_wb_period] Ошибка при синхронизации: {e}", exc_info=True)
        db.rollback()

        error_text = str(e)
        if wb_account and ("429" in error_text or "Too Many Requests" in error_text):
            retry_in_seconds = _set_seller_cooldown_seconds(wb_account, DEFAULT_COOLDOWN_SECONDS)
        else:
            retry_in_seconds = DEFAULT_COOLDOWN_SECONDS

        if task_id:
            sync_task = db.query(SyncTask).filter(SyncTask.id == task_id).first()
            if sync_task:
                if "429" in error_text or "Too Many Requests" in error_text:
                    _mark_task_pending_with_cooldown(sync_task, retry_in_seconds)
                else:
                    sync_task.status = "failed"
                    sync_task.error_message = error_text
                    sync_task.message = "Ошибка при синхронизации периода WB"
                    sync_task.completed_at = datetime.now()
                db.commit()

        # Обновляем запись идемпотентности при ошибке
        if idempotency_record:
            IdempotencyStore.update_record_status(
                db, idempotency_record.idempotency_key,
                "failed",
                error_message=str(e)
            )
        raise
    finally:
        # Освобождаем блокировку
        if lock and lock_token:
            try:
                lock.release(lock_key, lock_token)
                logger.info(f"[sync_wb_period] Блокировка освобождена")
            except Exception as e:
                logger.warning(f"[sync_wb_period] Ошибка при освобождении блокировки: {e}")

        db.close()
