"""
Celery задача для инкрементного обновления данных Wildberries с идемпотентностью
"""
from celery import shared_task
from datetime import date, datetime, timedelta
from app.utils.timezone import app_now
from sqlalchemy.orm import Session
import logging
import asyncio

from app.database import SessionLocal
from app.models.wb_account import WBAccount
from app.models.sales_data import SalesData
from app.models.cost_price import CostPrice
from app.models.sync_task import SyncTask
from app.services.wb_sync_service import WBSyncService
from app.services.advertising_sync_service import AdvertisingSyncService
from app.services.idempotency_store import IdempotencyStore
from app.services.distributed_lock import DistributedLock
from app.utils.cache import get_cache_client
from decimal import Decimal

logger = logging.getLogger(__name__)

SELLER_COOLDOWN_PREFIX = "wb_sync:seller_cooldown"
DEFAULT_COOLDOWN_SECONDS = 300


def _resolve_seller_cooldown_key(wb_account: WBAccount) -> str:
    seller_marker = str(wb_account.seller_id).strip() if wb_account.seller_id else f"user:{wb_account.user_id}"
    return f"{SELLER_COOLDOWN_PREFIX}:{seller_marker}"


def _get_seller_cooldown_seconds(wb_account: WBAccount) -> int | None:
    redis_client = get_cache_client()
    if not redis_client:
        return None
    try:
        ttl_value = redis_client.ttl(_resolve_seller_cooldown_key(wb_account))
        ttl = int(ttl_value)
        return ttl if ttl > 0 else None
    except Exception as error:
        logger.warning(
            "[wb_sync_cooldown] Не удалось прочитать seller cooldown для account_id=%s: %s",
            wb_account.id,
            error,
        )
        return None


def _set_seller_cooldown_seconds(wb_account: WBAccount, retry_in_seconds: int) -> int:
    normalized_retry = max(int(retry_in_seconds), 1)
    redis_client = get_cache_client()
    if not redis_client:
        return normalized_retry
    try:
        redis_client.setex(
            _resolve_seller_cooldown_key(wb_account),
            normalized_retry,
            str(normalized_retry),
        )
    except Exception as error:
        logger.warning(
            "[wb_sync_cooldown] Не удалось установить seller cooldown для account_id=%s: %s",
            wb_account.id,
            error,
        )
    return normalized_retry


def _mark_task_pending_with_cooldown(task: SyncTask, retry_in_seconds: int) -> None:
    task.status = "pending"
    task.message = (
        "WB_COOLDOWN:"
        f"{retry_in_seconds}:WB временно ограничил запросы. "
        f"Следующая попытка через {retry_in_seconds} сек."
    )


def _trigger_seller_safety_post_sync(user_id: int, wb_account_id: int, enrichment_ready: bool) -> None:
    if not enrichment_ready:
        logger.info(
            "[seller_safety_post_sync] Пропускаем seller-safety post-sync для user_id=%s wb_account_id=%s: данные еще не прошли enrichment-этапы",
            user_id,
            wb_account_id,
        )
        return

    try:
        from app.tasks.seller_safety_alerts import seller_safety_post_sync_eval

        seller_safety_post_sync_eval.delay(user_id=user_id, wb_account_id=wb_account_id)
        logger.info(
            "[seller_safety_post_sync] Поставлена задача seller_safety_post_sync_eval для user_id=%s wb_account_id=%s",
            user_id,
            wb_account_id,
        )
    except Exception as e:
        logger.warning(
            "[seller_safety_post_sync] Не удалось поставить seller-safety post-sync задачу: %s",
            e,
            exc_info=True,
        )


def get_distributed_lock() -> DistributedLock:
    """Получение distributed lock с Redis"""
    redis_client = get_cache_client()
    if redis_client:
        return DistributedLock(redis_client)
    logger.warning("Redis клиент не доступен, distributed lock будет отключен")
    return None


# def get_sync_db() -> Session:  <-- Удаляем, так как используем SessionLocal напрямую
#     return SessionLocal()


@shared_task
def sync_wb_incremental_for_all_accounts():
    """
    Обертка для запуска инкрементного обновления для всех активных аккаунтов
    Используется в Celery Beat для ежедневного обновления
    """
    logger.info("[sync_wb_incremental_for_all_accounts] Начало ежедневного инкрементного обновления для всех аккаунтов")

    db = SessionLocal()
    try:
        # Получаем только активные аккаунты, завершившие полную синхронизацию
        accounts = db.query(WBAccount).filter(
            WBAccount.is_active.is_(True),
            WBAccount.is_fully_synced.is_(True),
        ).all()
        logger.info(f"[sync_wb_incremental_for_all_accounts] Найдено {len(accounts)} активных аккаунтов")

        # Запускаем инкрементное обновление для каждого аккаунта
        for index, account in enumerate(accounts):
            logger.info(f"[sync_wb_incremental_for_all_accounts] Запуск обновления для аккаунта {account.id}")
            sync_wb_incremental.apply_async(
                kwargs={
                    "task_id": 0,  # task_id не используется для автоматического обновления
                    "wb_account_id": account.id,
                    "date_from": None,  # Автоматическое определение даты
                },
                countdown=index * 15,
            )

        logger.info(f"[sync_wb_incremental_for_all_accounts] Запущено обновление для {len(accounts)} аккаунтов")

    except Exception as e:
        logger.error(f"[sync_wb_incremental_for_all_accounts] Ошибка: {e}", exc_info=True)
    finally:
        db.close()


@shared_task
def check_corrections_for_all_accounts(days_back: int = 7):
    """
    Обертка для запуска проверки корректировок для всех активных аккаунтов
    Используется в Celery Beat для периодической проверки
    """
    logger.info(f"[check_corrections_for_all_accounts] Начало проверки корректировок за последние {days_back} дней")

    db = SessionLocal()
    try:
        # Получаем только активные аккаунты, завершившие полную синхронизацию
        accounts = db.query(WBAccount).filter(
            WBAccount.is_active.is_(True),
            WBAccount.is_fully_synced.is_(True),
        ).all()
        logger.info(f"[check_corrections_for_all_accounts] Найдено {len(accounts)} активных аккаунтов")

        # Запускаем проверку для каждого аккаунта
        for index, account in enumerate(accounts):
            logger.info(f"[check_corrections_for_all_accounts] Запуск проверки для аккаунта {account.id}")
            sync_wb_check_corrections.apply_async(
                kwargs={
                    "wb_account_id": account.id,
                    "days_back": days_back,
                },
                countdown=index * 15,
            )

        logger.info(f"[check_corrections_for_all_accounts] Запущена проверка для {len(accounts)} аккаунтов")

    except Exception as e:
        logger.error(f"[check_corrections_for_all_accounts] Ошибка: {e}", exc_info=True)
    finally:
        db.close()


@shared_task
def sync_wb_incremental(task_id: int, wb_account_id: int, date_from: date = None):
    """
    Инкрементное обновление данных за период с идемпотентностью

    Загружает только новые записи, которых нет в БД (по srid)

    Args:
        task_id: ID задачи синхронизации
        wb_account_id: ID аккаунта WB
        date_from: Дата начала периода (если не указана, используется последняя дата синхронизации)
    """
    logger.info(f"[sync_wb_incremental] Начало инкрементного обновления для аккаунта {wb_account_id}")

    db = SessionLocal()
    lock = get_distributed_lock()
    lock_token = None
    idempotency_record = None
    enrichment_ready = True
    wb_account = None

    try:
        # Получаем аккаунт
        wb_account = db.query(WBAccount).filter(WBAccount.id == wb_account_id).first()
        if not wb_account:
            logger.error(f"[sync_wb_incremental] Аккаунт не найден: {wb_account_id}")
            return

        seller_cooldown_seconds = _get_seller_cooldown_seconds(wb_account)
        if seller_cooldown_seconds:
            logger.info(
                "[sync_wb_incremental] Seller-level cooldown активен для account_id=%s: %s сек.",
                wb_account_id,
                seller_cooldown_seconds,
            )
            if task_id:
                sync_task = db.query(SyncTask).filter(SyncTask.id == task_id).first()
                if sync_task:
                    _mark_task_pending_with_cooldown(sync_task, seller_cooldown_seconds)
                    db.commit()
            return

        # Определяем период обновления
        if date_from is None:
            # Используем последнюю дату синхронизации + 1 день
            last_sale = db.query(SalesData).filter(
                SalesData.wb_account_id == wb_account_id
            ).order_by(SalesData.sale_dt.desc()).first()

            if last_sale:
                date_from = last_sale.sale_dt + timedelta(days=1)
                logger.info(f"[sync_wb_incremental] Последняя дата в БД: {last_sale.sale_dt}, загружаем с {date_from}")
            else:
                # Если данных нет, загружаем за последние 7 дней
                date_from = date.today() - timedelta(days=7)
                logger.info(f"[sync_wb_incremental] Данных нет, загружаем за последние 7 дней с {date_from}")

        date_to = date.today()

        logger.info(f"[sync_wb_incremental] Период обновления: {date_from} - {date_to}")

        # Проверка идемпотентности
        task_type = "incremental"
        is_duplicate, existing_record = IdempotencyStore.check_duplicate_operation(
            db, task_type, wb_account_id, date_from, date_to
        )

        if is_duplicate:
            if existing_record.status == "completed":
                logger.info(f"[sync_wb_incremental] Операция уже выполнена (идемпотентность)")
                return
            elif existing_record.status == "in_progress":
                logger.info(f"[sync_wb_incremental] Операция уже выполняется другим процессом")
                return

        # Создаем запись идемпотентности
        idempotency_record, is_new = IdempotencyStore.get_or_create_record(
            db, task_type, wb_account_id, date_from, date_to
        )

        if not is_new and idempotency_record.status == "completed":
            logger.info(f"[sync_wb_incremental] Операция пропущена (идемпотентность)")
            return

        # Получаем distributed lock
        # Не допускаем параллельных sync-задач одного аккаунта.
        lock_key = f"wb_sync:{wb_account_id}"
        if lock:
            try:
                lock_token = lock.acquire(
                    lock_key=lock_key,
                    ttl=7200,
                    timeout=30,  # Ждем до 30 секунд
                    retry_delay=1
                )
                if not lock_token:
                    logger.warning(f"[sync_wb_incremental] Не удалось получить блокировку")
                    return
                logger.info(f"[sync_wb_incremental] Блокировка получена")
            except Exception as e:
                logger.warning(f"[sync_wb_incremental] Ошибка при получении блокировки: {e}")

        # Считаем количество записей до обновления
        count_before = db.query(SalesData).filter(
            SalesData.wb_account_id == wb_account_id
        ).count()
        logger.info(f"[sync_wb_incremental] Количество записей до обновления: {count_before}")

        # Синхронизируем данные
        count_new = asyncio.run(WBSyncService.sync_sales_data(
            db, wb_account_id, date_from, date_to
        ))

        # Синхронизируем заказы за тот же период.
        # Нужно для корректного KPI "Заказано" на дашборде.
        orders_new = asyncio.run(WBSyncService.sync_orders_data(
            db, wb_account_id, date_from, date_to
        ))

        logger.info(f"[sync_wb_incremental] Загружено новых продаж: {count_new}")
        logger.info(f"[sync_wb_incremental] Загружено новых заказов: {orders_new}")

        # Считаем количество записей после обновления
        count_after = db.query(SalesData).filter(
            SalesData.wb_account_id == wb_account_id
        ).count()
        logger.info(f"[sync_wb_incremental] Количество записей после обновления: {count_after}")
        logger.info(f"[sync_wb_incremental] Разница: {count_after - count_before}")

        # Проверяем записи за период
        sales_data = db.query(SalesData).filter(
            SalesData.wb_account_id == wb_account_id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to
        ).all()

        logger.info(f"[sync_wb_incremental] Всего записей в БД за период {date_from} - {date_to}: {len(sales_data)}")

        # Проверяем классификацию
        unclassified = [s for s in sales_data if not s.operation_type or s.operation_type == "other"]
        if unclassified:
            logger.warning(f"[sync_wb_incremental] Неклассифицированные записи: {len(unclassified)}")
            for s in unclassified[:5]:
                logger.warning(f"  - nm_id={s.nm_id}, payment_reason={s.payment_reason}")

        # Синхронизация рекламных расходов после синхронизации продаж
        try:
            logger.info(f"[sync_wb_incremental] Начало синхронизации рекламных расходов за период {date_from} - {date_to}")
            
            # Синхронизируем рекламу за тот же период, что и продажи
            advertising_stats = asyncio.run(
                AdvertisingSyncService.sync_advertising_expenses(
                    db=db,
                    wb_account=wb_account,
                    date_from=date_from,
                    date_to=date_to,
                )
            )
            
            logger.info(
                f"[sync_wb_incremental] Синхронизация рекламы завершена: "
                f"кампаний={advertising_stats['campaigns_found']}, "
                f"записей={advertising_stats['stats_records']}, "
                f"сохранено={advertising_stats['records_saved']}, "
                f"сумма рекламы={advertising_stats['total_advertising']}"
            )
        except Exception as e:
            logger.warning(f"[sync_wb_incremental] Ошибка при синхронизации рекламных расходов (не критично): {e}", exc_info=True)
            db.rollback()
            enrichment_ready = False
            # Не прерываем процесс, если синхронизация рекламы не удалась

        # Применяем себестоимость к новым продажам за синхронизированный период
        try:
            logger.info(f"[sync_wb_incremental] Начало применения себестоимости к новым продажам за период {date_from} - {date_to}")
            
            # Получаем все себестоимости пользователя
            cost_prices = db.query(CostPrice).filter(
                CostPrice.user_id == wb_account.user_id
            ).all()
            
            if cost_prices:
                logger.info(f"[sync_wb_incremental] В базе найдено {len(cost_prices)} записей себестоимости")
                
                # Диагностическое логирование: примеры SKU из себестоимости
                logger.info(f"[sync_wb_incremental] Примеры SKU из себестоимости (первые 5): {[str(cp.sku) for cp in cost_prices[:5]]}")
                
                # Получаем новые продажи за период (без себестоимости или с нулевой себестоимостью)
                # Важно: применяем себестоимость только к операциям типа 'sale' (продажи),
                # а не к корректировкам, возвратам и другим операциям
                new_sales = db.query(SalesData).filter(
                    SalesData.wb_account_id == wb_account_id,
                    SalesData.sale_dt >= date_from,
                    SalesData.sale_dt <= date_to,
                    SalesData.operation_type.in_(('sale', 'sale_inferred')),  # Только продажи
                    (SalesData.cost_price.is_(None)) | (SalesData.cost_price == 0)
                ).all()
                
                logger.info(f"[sync_wb_incremental] Найдено {len(new_sales)} продаж (sale) без себестоимости, к которым можно применить себестоимость")
                
                # Диагностическое логирование: примеры nm_id и sku из продаж
                if new_sales:
                    sample_sales = new_sales[:10]
                    logger.info(f"[sync_wb_incremental] Примеры продаж (первые 10): nm_id=[{', '.join([str(s.nm_id) for s in sample_sales])}], sku=[{', '.join([str(s.sku or 'NULL') for s in sample_sales])}]")
                
                # Применяем себестоимость только к продажам за период
                updated_count = 0
                matches_by_nm_id = 0
                matches_by_sku = 0
                
                for cp in cost_prices:
                    # Приводим SKU к строке для сравнения
                    cp_sku_str = str(cp.sku).strip() if cp.sku else ""
                    
                    # Ищем продажи за период с данным SKU
                    # Улучшенная логика: сравниваем как строки, обрабатываем пустые значения
                    sales_to_update = []
                    for sale in new_sales:
                        # Проверяем совпадение по nm_id (если в себестоимости хранится nm_id)
                        sale_nm_id_str = str(sale.nm_id).strip() if sale.nm_id else ""
                        if sale_nm_id_str and cp_sku_str and sale_nm_id_str == cp_sku_str:
                            sales_to_update.append(sale)
                            matches_by_nm_id += 1
                            continue
                        
                        # Проверяем совпадение по sku (артикул продавца)
                        sale_sku_str = str(sale.sku).strip() if sale.sku else ""
                        if sale_sku_str and cp_sku_str and sale_sku_str == cp_sku_str:
                            sales_to_update.append(sale)
                            matches_by_sku += 1
                    
                    if sales_to_update:
                        for sale in sales_to_update:
                            sale.cost_price = cp.cost_price
                            # Пересчитываем прибыль, ROI и маржу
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
                if updated_count > 0:
                    logger.info(f"[sync_wb_incremental] Применена себестоимость к {updated_count} продажам за период")
                else:
                    logger.info(f"[sync_wb_incremental] Себестоимость применена к {updated_count} продажам (все продажи уже имеют себестоимость)")
                logger.info(f"[sync_wb_incremental] Статистика совпадений: по nm_id={matches_by_nm_id}, по sku={matches_by_sku}")
            else:
                logger.info(f"[sync_wb_incremental] Нет загруженной себестоимости для применения")
        except Exception as e:
            logger.warning(f"[sync_wb_incremental] Ошибка при применении себестоимости (не критично): {e}", exc_info=True)
            enrichment_ready = False
            # Не прерываем процесс, если применение себестоимости не удалось

        # Обновляем время последней синхронизации
        wb_account.last_sync_at = app_now()
        db.commit()
        
        # Инвалидируем кэш KPI для пользователя после синхронизации
        try:
            from app.utils.cache import invalidate_kpi_cache
            invalidate_kpi_cache(wb_account.user_id, wb_account_id)
            logger.info(f"[sync_wb_incremental] Кэш KPI инвалидирован для user_id={wb_account.user_id}")
        except Exception as e:
            logger.warning(f"[sync_wb_incremental] Ошибка инвалидации кэша (не критично): {e}")

        # Обновляем запись идемпотентности
        IdempotencyStore.update_record_status(
            db, idempotency_record.idempotency_key,
            "completed",
            {
                "records_imported": count_new,
                "orders_imported": orders_new
            },
            count_new + orders_new,
            count_new
        )

        _trigger_seller_safety_post_sync(wb_account.user_id, wb_account.id, enrichment_ready=enrichment_ready)

        logger.info(f"[sync_wb_incremental] Инкрементное обновление завершено успешно")

    except Exception as e:
        logger.error(f"[sync_wb_incremental] Ошибка при инкрементном обновлении: {e}", exc_info=True)
        db.rollback()

        error_text = str(e)
        if wb_account and ("429" in error_text or "Too Many Requests" in error_text):
            retry_in_seconds = _set_seller_cooldown_seconds(wb_account, DEFAULT_COOLDOWN_SECONDS)
        else:
            retry_in_seconds = DEFAULT_COOLDOWN_SECONDS

        if task_id and ("429" in error_text or "Too Many Requests" in error_text):
            sync_task = db.query(SyncTask).filter(SyncTask.id == task_id).first()
            if sync_task:
                _mark_task_pending_with_cooldown(sync_task, retry_in_seconds)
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
                logger.info(f"[sync_wb_incremental] Блокировка освобождена")
            except Exception as e:
                logger.warning(f"[sync_wb_incremental] Ошибка при освобождении блокировки: {e}")

        db.close()


@shared_task
def sync_wb_check_corrections(wb_account_id: int, days_back: int = 7):
    """
    Проверка корректирующих операций за последние N дней

    WB может делать корректировки данных, которые приходят как новые операции.
    Эта задача загружает данные за последние N дней и проверяет наличие новых записей.

    Args:
        wb_account_id: ID аккаунта WB
        days_back: Количество дней для проверки (по умолчанию 7)
    """
    logger.info(f"[sync_wb_check_corrections] Начало проверки корректировок за последние {days_back} дней")

    db = SessionLocal()
    try:
        enrichment_ready = True
        # Получаем аккаунт
        wb_account = db.query(WBAccount).filter(WBAccount.id == wb_account_id).first()
        if not wb_account:
            logger.error(f"[sync_wb_check_corrections] Аккаунт не найден: {wb_account_id}")
            return

        seller_cooldown_seconds = _get_seller_cooldown_seconds(wb_account)
        if seller_cooldown_seconds:
            logger.info(
                "[sync_wb_check_corrections] Seller-level cooldown активен для account_id=%s: %s сек.",
                wb_account_id,
                seller_cooldown_seconds,
            )
            return

        date_from = date.today() - timedelta(days=days_back)
        date_to = date.today()

        # Считаем количество записей до обновления за период
        count_before = db.query(SalesData).filter(
            SalesData.wb_account_id == wb_account_id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to
        ).count()

        logger.info(f"[sync_wb_check_corrections] Количество записей до проверки: {count_before}")

        # Синхронизируем данные
        count_new = asyncio.run(WBSyncService.sync_sales_data(
            db, wb_account_id, date_from, date_to
        ))

        # Считаем количество записей после обновления за период
        count_after = db.query(SalesData).filter(
            SalesData.wb_account_id == wb_account_id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to
        ).count()

        difference = count_after - count_before

        logger.info(f"[sync_wb_check_corrections] Проверка завершена. Было: {count_before}, стало: {count_after}, разница: {difference}")

        if difference > 0:
            logger.info(f"[sync_wb_check_corrections] Найдены новые записи (возможно корректировки WB): {difference}")
        elif difference < 0:
            logger.warning(f"[sync_wb_check_corrections] Странно: количество записей уменьшилось! Было: {count_before}, стало: {count_after}")
        else:
            logger.info(f"[sync_wb_check_corrections] Новых записей нет")

        # Синхронизация рекламных расходов после проверки корректировок
        try:
            logger.info(f"[sync_wb_check_corrections] Начало синхронизации рекламных расходов за период {date_from} - {date_to}")
            
            # Синхронизируем рекламу за тот же период, что и продажи
            advertising_stats = asyncio.run(
                AdvertisingSyncService.sync_advertising_expenses(
                    db=db,
                    wb_account=wb_account,
                    date_from=date_from,
                    date_to=date_to,
                )
            )
            
            logger.info(
                f"[sync_wb_check_corrections] Синхронизация рекламы завершена: "
                f"кампаний={advertising_stats['campaigns_found']}, "
                f"записей={advertising_stats['stats_records']}, "
                f"сохранено={advertising_stats['records_saved']}, "
                f"сумма рекламы={advertising_stats['total_advertising']}"
            )
        except Exception as e:
            logger.warning(f"[sync_wb_check_corrections] Ошибка при синхронизации рекламных расходов (не критично): {e}", exc_info=True)
            enrichment_ready = False
            # Не прерываем процесс, если синхронизация рекламы не удалась

        # Применяем себестоимость к новым продажам за проверенный период
        try:
            logger.info(f"[sync_wb_check_corrections] Начало применения себестоимости к новым продажам за период {date_from} - {date_to}")
            
            # Получаем все себестоимости пользователя
            cost_prices = db.query(CostPrice).filter(
                CostPrice.user_id == wb_account.user_id
            ).all()
            
            if cost_prices:
                logger.info(f"[sync_wb_check_corrections] В базе найдено {len(cost_prices)} записей себестоимости")
                
                # Диагностическое логирование: примеры SKU из себестоимости
                logger.info(f"[sync_wb_check_corrections] Примеры SKU из себестоимости (первые 5): {[str(cp.sku) for cp in cost_prices[:5]]}")
                
                # Получаем новые продажи за период (без себестоимости или с нулевой себестоимостью)
                # Важно: применяем себестоимость только к операциям типа 'sale' (продажи),
                # а не к корректировкам, возвратам и другим операциям
                new_sales = db.query(SalesData).filter(
                    SalesData.wb_account_id == wb_account_id,
                    SalesData.sale_dt >= date_from,
                    SalesData.sale_dt <= date_to,
                    SalesData.operation_type.in_(('sale', 'sale_inferred')),  # Только продажи
                    (SalesData.cost_price.is_(None)) | (SalesData.cost_price == 0)
                ).all()
                
                logger.info(f"[sync_wb_check_corrections] Найдено {len(new_sales)} продаж (sale) без себестоимости, к которым можно применить себестоимость")
                
                # Диагностическое логирование: примеры nm_id и sku из продаж
                if new_sales:
                    sample_sales = new_sales[:10]
                    logger.info(f"[sync_wb_check_corrections] Примеры продаж (первые 10): nm_id=[{', '.join([str(s.nm_id) for s in sample_sales])}], sku=[{', '.join([str(s.sku or 'NULL') for s in sample_sales])}]")
                
                # Применяем себестоимость только к продажам за период
                updated_count = 0
                matches_by_nm_id = 0
                matches_by_sku = 0
                
                for cp in cost_prices:
                    # Приводим SKU к строке для сравнения
                    cp_sku_str = str(cp.sku).strip() if cp.sku else ""
                    
                    # Ищем продажи за период с данным SKU
                    # Улучшенная логика: сравниваем как строки, обрабатываем пустые значения
                    sales_to_update = []
                    for sale in new_sales:
                        # Проверяем совпадение по nm_id (если в себестоимости хранится nm_id)
                        sale_nm_id_str = str(sale.nm_id).strip() if sale.nm_id else ""
                        if sale_nm_id_str and cp_sku_str and sale_nm_id_str == cp_sku_str:
                            sales_to_update.append(sale)
                            matches_by_nm_id += 1
                            continue
                        
                        # Проверяем совпадение по sku (артикул продавца)
                        sale_sku_str = str(sale.sku).strip() if sale.sku else ""
                        if sale_sku_str and cp_sku_str and sale_sku_str == cp_sku_str:
                            sales_to_update.append(sale)
                            matches_by_sku += 1
                    
                    if sales_to_update:
                        for sale in sales_to_update:
                            sale.cost_price = cp.cost_price
                            # Пересчитываем прибыль, ROI и маржу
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
                if updated_count > 0:
                    logger.info(f"[sync_wb_check_corrections] Применена себестоимость к {updated_count} продажам за период")
                else:
                    logger.info(f"[sync_wb_check_corrections] Себестоимость применена к {updated_count} продажам (все продажи уже имеют себестоимость)")
                logger.info(f"[sync_wb_check_corrections] Статистика совпадений: по nm_id={matches_by_nm_id}, по sku={matches_by_sku}")
            else:
                logger.info(f"[sync_wb_check_corrections] Нет загруженной себестоимости для применения")
        except Exception as e:
            logger.warning(f"[sync_wb_check_corrections] Ошибка при применении себестоимости (не критично): {e}", exc_info=True)
            enrichment_ready = False
            # Не прерываем процесс, если применение себестоимости не удалось

        # Обновляем время последней синхронизации
        wb_account.last_sync_at = app_now()
        db.commit()

        _trigger_seller_safety_post_sync(wb_account.user_id, wb_account.id, enrichment_ready=enrichment_ready)

    except Exception as e:
        logger.error(f"[sync_wb_check_corrections] Ошибка при проверке корректировок: {e}", exc_info=True)
        db.rollback()
        if 'wb_account' in locals() and wb_account and ("429" in str(e) or "Too Many Requests" in str(e)):
            _set_seller_cooldown_seconds(wb_account, DEFAULT_COOLDOWN_SECONDS)
        raise
    finally:
        db.close()
