"""
Celery задача для полной синхронизации истории Wildberries с прогрессом
"""
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session
from celery import shared_task
from app.models.wb_account import WBAccount
from app.models.sync_task import SyncTask
from app.models.sales_data import SalesData
from app.models.cost_price import CostPrice
from app.services.wb_service import WBService
from app.services.wb_stats_client import WBRateLimitError, WBStatsClient
from app.services.advertising_sync_service import AdvertisingSyncService
from app.services.idempotency_store import IdempotencyStore
from app.services.distributed_lock import DistributedLock
from app.tasks.wb_incremental_sync import (
    _get_seller_cooldown_seconds,
    _mark_task_pending_with_cooldown,
    _set_seller_cooldown_seconds,
)
from app.utils.encryption import decrypt_token
from app.utils.wb_parser import calculate_marketplace_commission, normalize_sales_data, classify_operation
from app.utils.timezone import app_now
from app.utils.cache import get_cache_client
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


def get_distributed_lock() -> DistributedLock:
    """Получение distributed lock с Redis"""
    redis_client = get_cache_client()
    if redis_client:
        return DistributedLock(redis_client)
    logger.warning("Redis клиент не доступен, distributed lock будет отключен")
    return None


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
               chunk_start: date, chunk_end: date, task_id: int, on_rate_limit=None) -> int:
    """
    Синхронизация одного чанка данных с использованием bulk операций

    Returns:
        Количество обработанных записей
    """
    logger.info(f"[sync_chunk] Начало синхронизации чанка {chunk_start} - {chunk_end}")
    logger.info(f"[sync_chunk] wb_account.id: {wb_account.id}")

    imported_count = 0
    rrdid = 0
    BULK_BATCH_SIZE = 1000  # Размер батча для bulk вставки

    while True:
        try:
            logger.info(f"[sync_chunk] Запрос к API с rrdid={rrdid}")
            sales_data = client.get_sales_report(
                date_from=chunk_start.isoformat(),
                date_to=chunk_end.isoformat(),
                rrdid=rrdid,
                on_rate_limit=on_rate_limit,
            )

            logger.info(f"[sync_chunk] Получено данных: {len(sales_data) if sales_data else 0} записей")

            if not sales_data:
                logger.info(f"[sync_chunk] Нет данных от API для периода {chunk_start} - {chunk_end}")
                break

            logger.info(f"Получено {len(sales_data)} записей от API для периода {chunk_start} - {chunk_end}")

            # Анализируем все уникальные значения doc_type_name и supplier_oper_name
            doc_types = set()
            oper_names = set()
            for item in sales_data:
                doc_type = item.get("doc_type_name", "") or item.get("docTypeName", "")
                oper_name = item.get("supplier_oper_name", "") or item.get("supplierOperName", "")
                if doc_type:
                    doc_types.add(doc_type)
                if oper_name:
                    oper_names.add(oper_name)
            
            logger.info(f"[DEBUG] Уникальные doc_type_name: {sorted(doc_types)}")
            logger.info(f"[DEBUG] Уникальные supplier_oper_name: {sorted(oper_names)}")

            logger.info(
                "Обрабатываем все операции WB без фильтра только продаж: %s записей",
                len(sales_data),
            )

            # Подготавливаем данные для bulk вставки
            bulk_insert_data = []
            bulk_update_data = []
            
            # Получаем существующие srid для быстрой проверки
            existing_srids = set(
                db.query(SalesData.srid).filter(
                    SalesData.wb_account_id == wb_account.id,
                    SalesData.srid.isnot(None)
                ).distinct().all()
            )
            existing_srids = {s[0] for s in existing_srids if s[0]}

            for item in sales_data:
                # Получаем srid для уникальной идентификации записи
                srid = str(item.get("odid", "") or item.get("rrd_id", "") or "")
                
                # Проверяем существующую запись по srid (если есть) или по комбинации nm_id + sale_dt
                if srid:
                    existing = db.query(SalesData).filter(
                        SalesData.user_id == wb_account.user_id,
                        SalesData.wb_account_id == wb_account.id,
                        SalesData.srid == srid
                    ).first()
                else:
                    # Fallback на старую логику, если srid отсутствует
                    existing = db.query(SalesData).filter(
                        SalesData.user_id == wb_account.user_id,
                        SalesData.wb_account_id == wb_account.id,
                        SalesData.nm_id == str(item.get("nm_id", "")),
                        SalesData.sale_dt == item.get("rr_dt", chunk_start)
                    ).first()

                # retail_price_withdisc_rub УЖЕ является ценой за единицу (подтверждено прямым запросом к WB API)
                # НЕ используем retail_amount как fallback, так как это другое поле (сумма после вычетов)
                retail_price_withdisc_rub = Decimal(str(item.get("retail_price_withdisc_rub", 0) or item.get("retailPriceWithdiscRub", 0) or 0))
                
                # retail_amount используется только для расчета комиссии, не для цены продажи
                retail_amount = Decimal(str(item.get("retail_amount", 0) or item.get("retailAmount", 0) or 0))
                
                ppvz_for_pay = Decimal(str(item.get("ppvz_for_pay", 0) or item.get("ppvzForPay", 0) or 0))
                delivery_rub = Decimal(str(item.get("delivery_rub", 0) or item.get("deliveryRub", 0) or 0))
                penalty = Decimal(str(item.get("penalty", 0) or 0))
                storage_fee = Decimal(str(item.get("storage_fee", 0) or item.get("storageFee", 0) or 0))
                acquiring_fee = Decimal(str(item.get("acquiring_fee", 0) or item.get("acquiringFee", 0) or 0))
                supplier_promo = Decimal(str(item.get("supplier_promo", 0) or item.get("supplierPromo", 0) or 0))

                quantity = item.get("quantity", 1)
                if quantity == 0:
                    quantity = 1

                delivery_method_raw = str(item.get("delivery_method", "") or "").strip().upper()
                is_fbo_delivery = delivery_method_raw in {"FBO", "FBW", "WB"}

                # Полная комиссия WB = валовая сумма товара - к перечислению - эквайринг.
                # ppvz_sales_commission не покрывает всю ставку кВВ, поэтому это только fallback.
                fallback_commission = Decimal(str(
                    item.get("ppvz_sales_commission", 0)
                    or item.get("ppvzSalesCommission", 0)
                    or item.get("commissionAmount", 0)
                    or item.get("commission", 0)
                    or 0
                ))
                total_sale_amount = retail_price_withdisc_rub * abs(Decimal(str(quantity)))
                commission = calculate_marketplace_commission(
                    total_sale_amount,
                    ppvz_for_pay,
                    acquiring_fee,
                    fallback_commission,
                )
                logistics = delivery_rub + Decimal(str(item.get("acceptance", 0) or item.get("acceptance", 0) or 0))

                # retail_price_withdisc_rub УЖЕ является ценой за единицу, НЕ делим на количество
                retail_price_per_unit = retail_price_withdisc_rub

                # Логирование первых 5 записей для диагностики
                if imported_count < 5:
                    logger.info(f"[sync_chunk] Запись #{imported_count + 1}: "
                               f"nm_id={item.get('nm_id')}, "
                               f"srid={item.get('odid') or item.get('rrd_id')}, "
                               f"quantity={quantity}, "
                               f"retail_price_withdisc_rub={item.get('retail_price_withdisc_rub')}, "
                               f"retail_amount={item.get('retail_amount')}, "
                               f"retail_amount_calculated={retail_amount}, "
                               f"retail_price_per_unit={retail_price_per_unit}, "
                               f"ppvz_for_pay={ppvz_for_pay}")

                if not existing:
                    # Создаем словарь с данными для нормализации
                    sale_data_for_normalize = {
                        "nmId": str(item.get("nm_id", "")),
                        "supplierArticle": item.get("sa_name", ""),
                        "date": item.get("rr_dt", chunk_start.isoformat() if hasattr(chunk_start, "isoformat") else str(chunk_start)),
                        "priceWithDisc": retail_price_per_unit,
                        "quantity": quantity,
                        "commissionAmount": commission,
                        "forPay": ppvz_for_pay,
                        "deliveryRub": logistics,
                        "storageFee": storage_fee,
                        "penalty": penalty,
                        "acquiringFee": acquiring_fee,
                        "supplierPromo": supplier_promo,
                        "category": item.get("subject_name", ""),
                        "brand": item.get("brand_name", ""),
                        "saleType": 1 if is_fbo_delivery else 0,
                        "warehouseName": "WB" if is_fbo_delivery else None,
                        "deliveryType": "FBO" if is_fbo_delivery else "FBS",
                        # Поля классификации из API v5
                        "doc_type_name": item.get("doc_type_name", ""),
                        "supplier_oper_name": item.get("supplier_oper_name", ""),
                        "odid": str(item.get("odid", "") or item.get("rrd_id", "")),
                    }

                    # Нормализуем данные
                    normalized = normalize_sales_data(sale_data_for_normalize)

                    # Классифицируем операцию
                    operation_type = classify_operation(normalized)

                    new_sale = SalesData(
                        user_id=wb_account.user_id,
                        wb_account_id=wb_account.id,
                        **normalized,
                        operation_type=operation_type,
                    )
                    db.add(new_sale)
                else:
                    # Обновляем существующую запись с классификацией
                    # Создаем словарь для нормализации (как для новых записей)
                    sale_data_for_normalize = {
                        "nmId": str(item.get("nm_id", "")),
                        "supplierArticle": item.get("sa_name", ""),
                        "date": item.get("rr_dt", chunk_start.isoformat() if hasattr(chunk_start, "isoformat") else str(chunk_start)),
                        "priceWithDisc": retail_price_per_unit,
                        "quantity": quantity,
                        "commissionAmount": commission,
                        "forPay": ppvz_for_pay,
                        "deliveryRub": logistics,
                        "storageFee": storage_fee,
                        "penalty": penalty,
                        "acquiringFee": acquiring_fee,
                        "supplierPromo": supplier_promo,
                        "category": item.get("subject_name", ""),
                        "brand": item.get("brand_name", ""),
                        "saleType": 1 if is_fbo_delivery else 0,
                        "warehouseName": "WB" if is_fbo_delivery else None,
                        "deliveryType": "FBO" if is_fbo_delivery else "FBS",
                        # Поля классификации из API v5
                        "doc_type_name": item.get("doc_type_name", ""),
                        "supplier_oper_name": item.get("supplier_oper_name", ""),
                        "odid": str(item.get("odid", "") or item.get("rrd_id", "")),
                    }
                    
                    # Нормализуем данные
                    normalized = normalize_sales_data(sale_data_for_normalize)
                    
                    # Классифицируем операцию
                    operation_type = classify_operation(normalized)
                    
                    # Обновляем все поля, включая operation_type
                    existing.price = retail_price_per_unit
                    existing.quantity = quantity
                    existing.commission = commission
                    existing.for_pay_amount = ppvz_for_pay
                    existing.logistics = delivery_rub + Decimal(str(item.get("acceptance", 0) or 0))
                    existing.delivery_rub = delivery_rub
                    existing.storage_fee = Decimal(str(item.get("storage_fee", 0) or item.get("storageFee", 0) or 0))
                    existing.penalty = Decimal(str(item.get("penalty", 0) or 0))
                    existing.acquiring_fee = Decimal(str(item.get("acquiring_fee", 0) or item.get("acquiringFee", 0) or 0))
                    existing.advertising = Decimal(str(item.get("supplier_promo", 0) or item.get("supplierPromo", 0) or 0))
                    existing.document_type = item.get("doc_type_name", "")
                    existing.payment_reason = item.get("supplier_oper_name", "")
                    existing.operation_type = operation_type  # Обновляем классификацию!
                    existing.srid = str(item.get("odid", "") or item.get("rrd_id", ""))

                imported_count += 1
                
                # Коммитим батчами для оптимизации (каждые BULK_BATCH_SIZE записей)
                if imported_count % BULK_BATCH_SIZE == 0:
                    db.commit()
                    logger.info(f"[sync_chunk] Сохранено {imported_count} записей (батч)")

            # Финальный коммит для оставшихся записей
            db.commit()
            logger.info(f"[sync_chunk] Всего сохранено {imported_count} записей за чанк {chunk_start} - {chunk_end}")

            rrdid = sales_data[-1].get('rrd_id', 0)

            if len(sales_data) < 100000:
                break

        except Exception as e:
            logger.error(f"Ошибка при загрузке чанка {chunk_start} - {chunk_end}: {e}")
            raise

    return imported_count


@shared_task(bind=True, name='app.tasks.wb_history_sync.sync_wb_full_history')
def sync_wb_full_history_impl(self, task_id: int, wb_account_id: int, date_from_str: str = None):
    """
    Celery задача для полной синхронизации истории Wildberries с идемпотентностью

    Args:
        self: Celery Task instance (bind=True)
        task_id: ID задачи синхронизации
        wb_account_id: ID аккаунта WB
        date_from_str: Опциональная дата начала синхронизации (YYYY-MM-DD)
    """
    logger.info(f"[sync_wb_full_history_impl] НАЧАЛО: task_id={task_id}, wb_account_id={wb_account_id}, date_from={date_from_str}")
    db = get_sync_db()
    client = None
    lock = get_distributed_lock()
    lock_token = None
    lock_key = f"wb_sync:{wb_account_id}"
    task = None
    wb_account = None
    idempotency_record = None

    try:
        task = db.query(SyncTask).filter(SyncTask.id == task_id).first()
        if not task:
            logger.error(f"SyncTask {task_id} not found")
            return

        logger.info(f"[sync_wb_full_history_impl] task найден: id={task.id}, status={task.status}")

        wb_account = db.query(WBAccount).filter(WBAccount.id == wb_account_id).first()
        if not wb_account:
            logger.error(f"WBAccount {wb_account_id} not found")
            task.status = "failed"
            task.error_message = f"WBAccount {wb_account_id} not found"
            task.message = "Аккаунт Wildberries не найден"
            task.completed_at = datetime.now()
            db.commit()
            return
        logger.info(f"[sync_wb_full_history_impl] wb_account найден: id={wb_account.id}, is_fully_synced={wb_account.is_fully_synced}")

        seller_cooldown_seconds = _get_seller_cooldown_seconds(wb_account)
        if seller_cooldown_seconds:
            logger.info(
                "[sync_wb_full_history_impl] Seller-level cooldown активен для account_id=%s: %s сек.",
                wb_account.id,
                seller_cooldown_seconds,
            )
            _mark_task_pending_with_cooldown(task, seller_cooldown_seconds)
            db.commit()
            return

        if not wb_account.is_fully_synced:
            logger.info(f"[sync_wb_full_history_impl] Запуск полной синхронизации")
            # Используем дату из параметра, из задачи или значение по умолчанию
            if date_from_str:
                start_date = datetime.strptime(date_from_str, "%Y-%m-%d").date()
                logger.info(f"[sync_wb_full_history_impl] Используем дату начала из параметра: {start_date}")
            elif task.date_from:
                start_date = task.date_from
                logger.info(f"[sync_wb_full_history_impl] Используем дату начала из задачи: {start_date}")
            else:
                start_date = WB_DATA_AVAILABLE_FROM
                logger.info(f"[sync_wb_full_history_impl] Используем дату по умолчанию: {start_date}")

            task_type = "full_history"
        else:
            if wb_account.last_sync_at:
                start_date = wb_account.last_sync_at.date() - timedelta(days=14)
            else:
                start_date = WB_DATA_AVAILABLE_FROM

            task_type = "incremental"

        end_date = date.today()

        logger.info(f"[sync_wb_full_history_impl] start_date={start_date}, end_date={end_date}, start_date >= end_date: {start_date >= end_date}")

        # Проверка идемпотентности перед выполнением
        is_duplicate, existing_record = IdempotencyStore.check_duplicate_operation(
            db, task_type, wb_account_id, start_date, end_date
        )

        if is_duplicate:
            # Операция уже выполнена или выполняется
            if existing_record.status == "completed":
                task.status = "completed"
                task.progress = 100
                task.message = f"Операция уже выполнена ранее (idempotency key: {existing_record.idempotency_key[:20]}...)"
                task.completed_at = datetime.now()
                task.records_imported = existing_record.records_imported
                db.commit()
                logger.info(f"[sync_wb_full_history_impl] Операция пропущена (идемпотентность)")
                return
            elif existing_record.status == "in_progress":
                task.status = "pending"
                task.message = f"Операция уже выполняется другим процессом (idempotency key: {existing_record.idempotency_key[:20]}...)"
                db.commit()
                logger.info(f"[sync_wb_full_history_impl] Операция пропущена (выполняется другим процессом)")
                return

        # Создаем запись идемпотентности
        idempotency_record, is_new = IdempotencyStore.get_or_create_record(
            db, task_type, wb_account_id, start_date, end_date
        )

        if not is_new and idempotency_record.status == "completed":
            # Запись уже существует и завершена
            task.status = "completed"
            task.progress = 100
            task.message = f"Операция уже выполнена ранее (idempotency key: {idempotency_record.idempotency_key[:20]}...)"
            task.completed_at = datetime.now()
            task.records_imported = idempotency_record.records_imported
            db.commit()
            logger.info(f"[sync_wb_full_history_impl] Операция пропущена (идемпотентность)")
            return

        # Получаем distributed lock
        # Сериализуем все sync-задачи одного аккаунта, чтобы не создавать burst запросов к WB.
        if lock:
            try:
                lock_token = lock.acquire(
                    lock_key=lock_key,
                    ttl=86400,  # Полная синхронизация может идти долго
                    timeout=60,  # Ждем до 1 минуты
                    retry_delay=1
                )
                if not lock_token:
                    # Не удалось получить блокировку
                    task.status = "pending"
                    task.message = f"Не удалось получить блокировку (возможно, операция выполняется другим процессом)"
                    db.commit()
                    logger.warning(f"[sync_wb_full_history_impl] Не удалось получить блокировку")
                    return
                logger.info(f"[sync_wb_full_history_impl] Блокировка получена")
            except Exception as e:
                logger.warning(f"[sync_wb_full_history_impl] Ошибка при получении блокировки: {e}")
                # Продолжаем без блокировки если она не критична

        if start_date > end_date:
            task.status = "completed"
            task.progress = 100
            task.message = "Данные актуальны, загрузка не требуется"
            task.completed_at = datetime.now()
            db.commit()
            # Обновляем запись идемпотентности
            IdempotencyStore.update_record_status(
                db, idempotency_record.idempotency_key,
                "completed",
                {"message": "Данные актуальны"},
                0, 0
            )
            return

        total_days = (end_date - start_date).days
        total_chunks = (total_days // CHUNK_SIZE_DAYS) + (1 if total_days % CHUNK_SIZE_DAYS > 0 else 0)

        task.status = "running"
        task.error_message = None
        task.started_at = datetime.now()
        task.task_type = task_type
        task.date_from = start_date
        task.date_to = end_date
        task.total_records = total_chunks * 50000
        task.message = f"Подготовка к загрузке {total_days} дней ({total_chunks} чанков)..."
        task.progress = 0
        db.commit()

        logger.info(f"[sync_wb_full_history_impl] task_id={task_id}, wb_account_id={wb_account_id}")
        logger.info(f"[sync_wb_full_history_impl] start_date={start_date}, end_date={end_date}")
        logger.info(f"[sync_wb_full_history_impl] total_chunks={total_chunks}, total_days={total_days}")

        decrypted_api_key = decrypt_token(wb_account.api_key)
        logger.info(f"[sync_wb_full_history_impl] API ключ расшифрован")
        client = WBStatsClient(decrypted_api_key)

        chunk_index = 0
        records_imported = 0
        orders_imported = 0
        current_date = start_date

        backoff_delay = BACKOFF_INITIAL

        def handle_rate_limit(wait_seconds: int, attempt: int, max_retries: int, response=None) -> None:
            retry_in_seconds = _set_seller_cooldown_seconds(wb_account, wait_seconds)
            task.status = "running"
            task.message = (
                f"WB_COOLDOWN:{retry_in_seconds}:WB временно ограничил запросы. "
                f"Следующая попытка через {retry_in_seconds} сек. "
                f"Повтор {attempt}/{max_retries}."
            )
            db.commit()

        while current_date < end_date:
            chunk_end = min(current_date + timedelta(days=CHUNK_SIZE_DAYS), end_date)

            progress = int((chunk_index / total_chunks) * 100)
            message = f"Загрузка истории продаж... {progress}%"
            update_task_progress(db, task_id, progress, message, records_imported)
            logger.info(f"Синхронизация чанка {chunk_index + 1}/{total_chunks}: {current_date} - {chunk_end}")

            try:
                chunk_imported = sync_chunk(
                    db, client, wb_account, current_date, chunk_end, task_id, on_rate_limit=handle_rate_limit
                )
                records_imported += chunk_imported

                # Синхронизируем заказы за тот же чанк, что и продажи.
                # Это нужно для корректного расчета KPI "Заказано" в дашборде.
                try:
                    import asyncio
                    chunk_orders = asyncio.run(
                        WBService.sync_orders_data(
                            db,
                            wb_account.id,
                            current_date,
                            chunk_end,
                        )
                    )
                    orders_imported += chunk_orders
                    logger.info(
                        f"[sync_wb_full_history_impl] Заказы за чанк {current_date} - {chunk_end}: {chunk_orders}"
                    )
                except Exception as orders_error:
                    logger.warning(
                        f"[sync_wb_full_history_impl] Ошибка синхронизации заказов за чанк {current_date} - {chunk_end} (не критично): {orders_error}",
                        exc_info=True,
                    )

                backoff_delay = BACKOFF_INITIAL

                time.sleep(REQUEST_DELAY_SECONDS)

            except Exception as e:
                logger.error(f"Ошибка при синхронизации чанка {current_date} - {chunk_end}: {e}")

                if isinstance(e, WBRateLimitError):
                    retry_in_seconds = e.retry_in_seconds
                    logger.warning(
                        "[sync_wb_full_history_impl] WB rate limit для account_id=%s. Ожидание %s сек. по заголовкам WB.",
                        wb_account.id,
                        retry_in_seconds,
                    )
                    retry_in_seconds = _set_seller_cooldown_seconds(wb_account, retry_in_seconds)
                    _mark_task_pending_with_cooldown(task, retry_in_seconds)
                    db.commit()
                    time.sleep(retry_in_seconds)
                    task.status = "running"
                    task.message = f"Продолжаем загрузку после cooldown WB..."
                    db.commit()
                    continue

                if "429" in str(e) or "Too Many Requests" in str(e):
                    retry_in_seconds = _set_seller_cooldown_seconds(wb_account, backoff_delay)
                    _mark_task_pending_with_cooldown(task, retry_in_seconds)
                    db.commit()
                    time.sleep(retry_in_seconds)
                    task.status = "running"
                    task.message = "Продолжаем загрузку после cooldown WB..."
                    db.commit()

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

            # Переходим к следующему дню после текущего чанка,
            # чтобы не пересекать интервалы и не дублировать записи.
            current_date = chunk_end + timedelta(days=1)
            chunk_index += 1

        # Синхронизация рекламных расходов после синхронизации продаж
        # Используем asyncio.run() для выполнения асинхронной функции в синхронном контексте
        # Синхронизируем за тот же период, что и продажи, по чанкам
        try:
            import asyncio
            logger.info(f"Начало синхронизации рекламных расходов для аккаунта {wb_account_id} за период {start_date} - {end_date}")
            task.message = "Синхронизация рекламных расходов..."
            db.commit()
            
            # Синхронизируем рекламу по чанкам (как и продажи) для больших периодов
            # Разбиваем период на чанки по 30 дней для избежания проблем с API
            advertising_chunk_size = 30
            current_date = start_date
            total_advertising_stats = {
                "campaigns_found": 0,
                "stats_records": 0,
                "records_saved": 0,
                "total_advertising": Decimal(0),
            }
            
            chunk_index = 0
            while current_date <= end_date:
                chunk_end = min(current_date + timedelta(days=advertising_chunk_size), end_date)
                logger.info(f"Синхронизация рекламы: чанк {chunk_index + 1} ({current_date} - {chunk_end})")
                
                try:
                    advertising_stats = asyncio.run(
                        AdvertisingSyncService.sync_advertising_expenses(
                            db=db,
                            wb_account=wb_account,
                            date_from=current_date,
                            date_to=chunk_end,
                        )
                    )
                    
                    # Суммируем статистику
                    total_advertising_stats["campaigns_found"] = max(
                        total_advertising_stats["campaigns_found"],
                        advertising_stats["campaigns_found"]
                    )
                    total_advertising_stats["stats_records"] += advertising_stats["stats_records"]
                    total_advertising_stats["records_saved"] += advertising_stats["records_saved"]
                    total_advertising_stats["total_advertising"] += advertising_stats["total_advertising"]
                    
                    # Задержка между чанками (как в синхронизации продаж - 60 секунд)
                    time.sleep(REQUEST_DELAY_SECONDS)
                    
                except Exception as e:
                    error_str = str(e)
                    if "429" in error_str or "too many requests" in error_str.lower():
                        # Rate limit - используем экспоненциальную задержку
                        backoff_delay = BACKOFF_INITIAL
                        logger.warning(
                            f"Rate limit при синхронизации рекламы за период {current_date} - {chunk_end}. "
                            f"Ожидание {backoff_delay} сек..."
                        )
                        time.sleep(backoff_delay)
                        # Повторяем попытку для этого чанка
                        chunk_index -= 1
                        current_date = current_date - timedelta(days=advertising_chunk_size)
                        continue
                    else:
                        logger.warning(f"Ошибка при синхронизации рекламы за период {current_date} - {chunk_end}: {e}")
                        # Продолжаем с следующим чанком
                
                current_date = chunk_end + timedelta(days=1)
                chunk_index += 1
            
            logger.info(
                f"Синхронизация рекламы завершена: "
                f"кампаний={total_advertising_stats['campaigns_found']}, "
                f"записей={total_advertising_stats['stats_records']}, "
                f"сохранено записей={total_advertising_stats['records_saved']}, "
                f"сумма рекламы={total_advertising_stats['total_advertising']}"
            )
        except Exception as e:
            logger.warning(f"Ошибка при синхронизации рекламных расходов (не критично): {e}", exc_info=True)
            # Не прерываем процесс, если синхронизация рекламы не удалась

        task.status = "completed"
        task.progress = 100
        task.message = f"Загружено продаж: {records_imported}, заказов: {orders_imported}"
        task.records_imported = records_imported
        task.completed_at = datetime.now()

        wb_account.is_fully_synced = True
        wb_account.last_sync_at = app_now()
        if task_type == "full_history":
            wb_account.first_sync_task_id = task.id

        # Применяем себестоимость к новым продажам после полной синхронизации
        try:
            logger.info(f"[sync_wb_full_history_impl] Начало применения себестоимости к новым продажам")
            
            # Получаем все себестоимости пользователя
            cost_prices = db.query(CostPrice).filter(
                CostPrice.user_id == wb_account.user_id
            ).all()
            
            if cost_prices:
                logger.info(f"[sync_wb_full_history_impl] Найдено {len(cost_prices)} записей себестоимости для применения")
                
                # Получаем период синхронизации из задачи
                sync_date_from = task.date_from if task.date_from else WB_DATA_AVAILABLE_FROM
                sync_date_to = task.date_to if task.date_to else date.today()
                
                # Получаем новые продажи за период (без себестоимости или с нулевой себестоимостью)
                new_sales = db.query(SalesData).filter(
                    SalesData.wb_account_id == wb_account_id,
                    SalesData.sale_dt >= sync_date_from,
                    SalesData.sale_dt <= sync_date_to,
                    (SalesData.cost_price.is_(None)) | (SalesData.cost_price == 0)
                ).all()
                
                logger.info(f"[sync_wb_full_history_impl] Найдено {len(new_sales)} новых продаж без себестоимости")
                
                # Применяем себестоимость только к продажам за период
                updated_count = 0
                for cp in cost_prices:
                    # Ищем продажи за период с данным SKU
                    sales_to_update = db.query(SalesData).filter(
                        SalesData.wb_account_id == wb_account_id,
                        SalesData.sale_dt >= sync_date_from,
                        SalesData.sale_dt <= sync_date_to,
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
                
                logger.info(f"[sync_wb_full_history_impl] Применена себестоимость к {updated_count} новым продажам")
            else:
                logger.info(f"[sync_wb_full_history_impl] Нет загруженной себестоимости для применения")
        except Exception as e:
            logger.warning(f"[sync_wb_full_history_impl] Ошибка при применении себестоимости (не критично): {e}", exc_info=True)
            # Не прерываем процесс, если применение себестоимости не удалось

        db.commit()
        logger.info(
            f"Синхронизация успешно завершена для аккаунта {wb_account_id}: "
            f"продаж={records_imported}, заказов={orders_imported}"
        )

        # Обновляем запись идемпотентности
        IdempotencyStore.update_record_status(
            db, idempotency_record.idempotency_key,
            "completed",
            {
                "records_imported": records_imported,
                "orders_imported": orders_imported,
                "task_id": task_id
            },
            records_imported + orders_imported,
            records_imported
        )

    except Exception as e:
        logger.error(f"Критическая ошибка при синхронизации аккаунта {wb_account_id}: {e}", exc_info=True)
        db.rollback()
        if task is not None:
            task.status = "failed"
            task.error_message = str(e)
            task.message = "Синхронизация завершилась с ошибкой"
            task.completed_at = datetime.now()
            db.commit()

        # Обновляем запись идемпотентности при ошибке
        if idempotency_record:
            IdempotencyStore.update_record_status(
                db, idempotency_record.idempotency_key,
                "failed",
                error_message=str(e)
            )
    finally:
        # Освобождаем блокировку
        if lock and lock_token:
            try:
                lock.release(lock_key, lock_token)
                logger.info(f"[sync_wb_full_history_impl] Блокировка освобождена")
            except Exception as e:
                logger.warning(f"[sync_wb_full_history_impl] Ошибка при освобождении блокировки: {e}")

        if client:
            client.close()
        db.close()

# Экспорт для совместимости (старое название)
sync_wb_full_history = sync_wb_full_history_impl


@shared_task(bind=True, name="sync_advertising_expenses")
def sync_advertising_expenses_task(self, wb_account_id: int, date_from: str = None, date_to: str = None):
    """
    Celery задача для синхронизации рекламных расходов из Adv API за весь период
    
    Args:
        wb_account_id: ID аккаунта WB
        date_from: Дата начала периода (YYYY-MM-DD), если None - с начала доступности данных WB
        date_to: Дата окончания периода (YYYY-MM-DD), если None - сегодня
    """
    logger.info(f"[sync_advertising_expenses_task] НАЧАЛО: wb_account_id={wb_account_id}")
    db = get_sync_db()
    
    try:
        wb_account = db.query(WBAccount).filter(WBAccount.id == wb_account_id).first()
        if not wb_account:
            logger.error(f"WBAccount {wb_account_id} not found")
            return
        
        # Определяем период синхронизации
        if date_to:
            end_date = datetime.strptime(date_to, "%Y-%m-%d").date()
        else:
            end_date = date.today()
        
        if date_from:
            start_date = datetime.strptime(date_from, "%Y-%m-%d").date()
        else:
            # По умолчанию синхронизируем с начала доступности данных WB (как для продаж)
            start_date = WB_DATA_AVAILABLE_FROM
        
        logger.info(f"[sync_advertising_expenses_task] Период: {start_date} - {end_date}")
        
        # Синхронизируем рекламу по чанкам (как и продажи) для больших периодов
        import asyncio
        advertising_chunk_size = 30
        current_date = start_date
        total_stats = {
            "campaigns_found": 0,
            "stats_records": 0,
            "records_saved": 0,
            "total_advertising": Decimal(0),
        }
        
        chunk_index = 0
        total_chunks = ((end_date - start_date).days // advertising_chunk_size) + 1
        
        while current_date <= end_date:
            chunk_end = min(current_date + timedelta(days=advertising_chunk_size), end_date)
            chunk_index += 1
            
            logger.info(f"[sync_advertising_expenses_task] Чанк {chunk_index}/{total_chunks}: {current_date} - {chunk_end}")
            
            try:
                stats = asyncio.run(
                    AdvertisingSyncService.sync_advertising_expenses(
                        db=db,
                        wb_account=wb_account,
                        date_from=current_date,
                        date_to=chunk_end,
                    )
                )
                
                # Суммируем статистику
                total_stats["campaigns_found"] = max(
                    total_stats["campaigns_found"],
                    stats["campaigns_found"]
                )
                total_stats["stats_records"] += stats["stats_records"]
                total_stats["records_saved"] += stats["records_saved"]
                total_stats["total_advertising"] += stats["total_advertising"]
                
                # Небольшая задержка между запросами
                time.sleep(2)
                
            except Exception as e:
                logger.warning(f"[sync_advertising_expenses_task] Ошибка при синхронизации чанка {current_date} - {chunk_end}: {e}")
                # Продолжаем с следующим чанком
            
            current_date = chunk_end + timedelta(days=1)
        
        logger.info(
            f"[sync_advertising_expenses_task] Синхронизация завершена: "
            f"кампаний={total_stats['campaigns_found']}, "
            f"записей={total_stats['stats_records']}, "
            f"сохранено записей={total_stats['records_saved']}, "
            f"сумма рекламы={total_stats['total_advertising']}"
        )
        
        return {
            "status": "completed",
            "campaigns_found": total_stats['campaigns_found'],
            "stats_records": total_stats['stats_records'],
            "records_saved": total_stats['records_saved'],
            "total_advertising": float(total_stats['total_advertising']),
        }
        
    except Exception as e:
        logger.error(f"[sync_advertising_expenses_task] Ошибка: {e}", exc_info=True)
        raise
    finally:
        db.close()
