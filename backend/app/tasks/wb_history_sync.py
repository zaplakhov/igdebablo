"""
Celery задача для полной синхронизации истории Wildberries с прогрессом
"""
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session
from app.models.wb_account import WBAccount
from app.models.sync_task import SyncTask
from app.models.sales_data import SalesData
from app.services.wb_stats_client import WBStatsClient
from app.utils.encryption import decrypt_token
from decimal import Decimal
import logging
import time

logger = logging.getLogger(__name__)

WB_DATA_AVAILABLE_FROM = date(2024, 1, 29)
CHUNK_SIZE_DAYS = 30
REQUEST_DELAY_SECONDS = 60
BACKOFF_INITIAL = 60
BACKOFF_MULTIPLIER = 2
BACKOFF_MAX = 300


def get_sync_db() -> Session:
    """Получение сессии БД для Celery задачи"""
    from app.database import SessionLocal
    return SessionLocal()


def update_task_progress(db: Session, task_id: int, progress: int, message: str,
                      records_imported: int = 0, total_records: int = 0):
    """Обновление прогресса задачи"""
    task = db.query(SyncTask).filter(SyncTask.id == task_id).first()
    if task:
        task.progress = progress
        task.message = message
        task.records_imported = records_imported
        if total_records > 0:
            task.total_records = total_records
        db.commit()
    return task


def sync_chunk(db: Session, client: WBStatsClient, wb_account: WBAccount,
               chunk_start: date, chunk_end: date, task_id: int) -> int:
    """
    Синхронизация одного чанка данных

    Returns:
        Количество импортированных записей
    """
    imported_count = 0
    rrdid = 0

    while True:
        try:
            sales_data = client.get_sales_report(
                date_from=chunk_start.isoformat(),
                date_to=chunk_end.isoformat(),
                rrd_id=rrdid
            )

            if not sales_data:
                break

            for item in sales_data:
                existing = db.query(SalesData).filter(
                    SalesData.user_id == wb_account.user_id,
                    SalesData.wb_account_id == wb_account.id,
                    SalesData.nm_id == str(item.get("nm_id", "")),
                    SalesData.sale_dt == item.get("rr_dt", chunk_start)
                ).first()

                if not existing:
                    retail_amount = Decimal(str(item.get("retail_amount", 0) or 0))
                    ppvz_for_pay = Decimal(str(item.get("ppvz_for_pay", 0) or 0))
                    delivery_rub = Decimal(str(item.get("delivery_rub", 0) or 0))
                    penalty = Decimal(str(item.get("penalty", 0) or 0))
                    storage_fee = Decimal(str(item.get("storage_fee", 0) or 0))
                    acquiring_fee = Decimal(str(item.get("acquiring_fee", 0) or 0))
                    supplier_promo = Decimal(str(item.get("supplier_promo", 0) or 0))

                    commission = abs(retail_amount - ppvz_for_pay) if retail_amount > 0 else Decimal(0)
                    logistics = delivery_rub + Decimal(str(item.get("acceptance", 0) or 0))

                    new_sale = SalesData(
                        user_id=wb_account.user_id,
                        wb_account_id=wb_account.id,
                        nm_id=str(item.get("nm_id", "")),
                        sku=item.get("sa_name"),
                        sale_dt=item.get("rr_dt", chunk_start),
                        price=Decimal(str(item.get("retail_price_withdisc_rub", 0) or 0)) / Decimal(str(item.get("quantity", 1))),
                        quantity=item.get("quantity", 1),
                        commission=commission,
                        logistics=logistics,
                        delivery_rub=delivery_rub,
                        storage_fee=storage_fee,
                        penalty=penalty,
                        acquiring_fee=acquiring_fee,
                        advertising=supplier_promo,
                        category=item.get("subject_name"),
                        brand=item.get("brand_name"),
                        delivery_type="FBO" if item.get("delivery_method") == "FBO" else "FBS",
                    )
                    db.add(new_sale)
                    imported_count += 1
                else:
                    existing.price = Decimal(str(item.get("retail_price_withdisc_rub", 0) or 0)) / Decimal(str(item.get("quantity", 1)))
                    existing.commission = abs(retail_amount - ppvz_for_pay) if retail_amount > 0 else Decimal(0)
                    existing.logistics = delivery_rub + Decimal(str(item.get("acceptance", 0) or 0))
                    existing.delivery_rub = delivery_rub
                    existing.storage_fee = Decimal(str(item.get("storage_fee", 0) or 0))
                    existing.penalty = Decimal(str(item.get("penalty", 0) or 0))
                    existing.acquiring_fee = Decimal(str(item.get("acquiring_fee", 0) or 0))
                    existing.advertising = Decimal(str(item.get("supplier_promo", 0) or 0))

            db.commit()

            rrdid = sales_data[-1].get('rrd_id', 0)

            if len(sales_data) < 100000:
                break

        except Exception as e:
            logger.error(f"Ошибка при загрузке чанка {chunk_start} - {chunk_end}: {e}")
            raise

    return imported_count


def sync_wb_full_history(task_id: int, wb_account_id: int):
    """
    Celery задача для полной синхронизации истории Wildberries

    Args:
        task_id: ID задачи синхронизации
        wb_account_id: ID аккаунта WB
    """
    db = get_sync_db()
    client = None

    try:
        wb_account = db.query(WBAccount).filter(WBAccount.id == wb_account_id).first()
        if not wb_account:
            logger.error(f"WBAccount {wb_account_id} not found")
            return

        task = db.query(SyncTask).filter(SyncTask.id == task_id).first()
        if not task:
            logger.error(f"SyncTask {task_id} not found")
            return

        if not wb_account.is_fully_synced:
            start_date = WB_DATA_AVAILABLE_FROM

            if wb_account.created_at.date() > start_date:
                start_date = wb_account.created_at.date()

            task_type = "full_history"
        else:
            if wb_account.last_sync_at:
                start_date = wb_account.last_sync_at.date() - timedelta(days=14)
            else:
                start_date = WB_DATA_AVAILABLE_FROM

            task_type = "incremental"

        end_date = date.today()

        if start_date >= end_date:
            task.status = "completed"
            task.progress = 100
            task.message = "Данные актуальны, загрузка не требуется"
            task.completed_at = datetime.now()
            db.commit()
            return

        total_days = (end_date - start_date).days
        total_chunks = (total_days // CHUNK_SIZE_DAYS) + (1 if total_days % CHUNK_SIZE_DAYS > 0 else 0)

        task.status = "running"
        task.started_at = datetime.now()
        task.task_type = task_type
        task.date_from = start_date
        task.date_to = end_date
        task.total_records = total_chunks * 50000
        task.message = f"Подготовка к загрузке {total_days} дней ({total_chunks} чанков)..."
        task.progress = 0
        db.commit()

        decrypted_api_key = decrypt_token(wb_account.api_key)
        client = WBStatsClient(decrypted_api_key)

        chunk_index = 0
        records_imported = 0
        current_date = start_date

        backoff_delay = BACKOFF_INITIAL

        while current_date < end_date:
            chunk_end = min(current_date + timedelta(days=CHUNK_SIZE_DAYS), end_date)

            progress = int((chunk_index / total_chunks) * 100)
            message = f"Загрузка истории продаж... {progress}%"
            update_task_progress(db, task_id, progress, message, records_imported)
            logger.info(f"Синхронизация чанка {chunk_index + 1}/{total_chunks}: {current_date} - {chunk_end}")

            try:
                chunk_imported = sync_chunk(
                    db, client, wb_account, current_date, chunk_end, task_id
                )
                records_imported += chunk_imported

                backoff_delay = BACKOFF_INITIAL

                time.sleep(REQUEST_DELAY_SECONDS)

            except Exception as e:
                logger.error(f"Ошибка при синхронизации чанка {current_date} - {chunk_end}: {e}")

                if "429" in str(e) or "Too Many Requests" in str(e):
                    task.message = f"Rate limit exceeded. Повторная попытка через {backoff_delay} сек..."
                    db.commit()
                    time.sleep(backoff_delay)

                    backoff_delay = min(backoff_delay * BACKOFF_MULTIPLIER, BACKOFF_MAX)
                    continue

                task.status = "failed"
                task.error_message = str(e)
                task.completed_at = datetime.now()
                db.commit()

                if task.retry_count < 3:
                    task.retry_count += 1
                    raise e
                return

            current_date = chunk_end
            chunk_index += 1

        task.status = "completed"
        task.progress = 100
        task.message = f"Загружено {records_imported} записей"
        task.records_imported = records_imported
        task.completed_at = datetime.now()

        wb_account.is_fully_synced = True
        wb_account.last_sync_at = datetime.now()
        if task_type == "full_history":
            wb_account.first_sync_task_id = task.id

        db.commit()
        logger.info(f"Синхронизация успешно завершена для аккаунта {wb_account_id}: {records_imported} записей")

    except Exception as e:
        logger.error(f"Критическая ошибка при синхронизации аккаунта {wb_account_id}: {e}", exc_info=True)
        if task:
            task.status = "failed"
            task.error_message = str(e)
            task.completed_at = datetime.now()
            db.commit()
    finally:
        if client:
            client.close()
        db.close()
