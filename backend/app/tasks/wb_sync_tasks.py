"""
Celery задачи для синхронизации данных Wildberries
"""
from datetime import datetime, timedelta, date
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database import SessionLocal
from app.models.shop import Shop
from app.models.wb_sales_report import WBSalesReport
from app.models.wb_storage import WBStorage
from app.services.wb_stats_client import WBStatsClient
from app.utils.encryption import decrypt_token
import logging

# Импортируем Celery только если он установлен
try:
    from app.celery_app import celery_app
    if celery_app:
        # Декорируем функции только если Celery доступен
        sync_shop_stats_task = celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
        sync_all_shops_task = celery_app.task
    else:
        # Заглушки для декораторов
        def sync_shop_stats_task(func):
            return func
        def sync_all_shops_task(func):
            return func
except ImportError:
    # Если Celery не установлен, используем заглушки
    def sync_shop_stats_task(func):
        return func
    def sync_all_shops_task(func):
        return func

logger = logging.getLogger(__name__)


def get_db() -> Session:
    """Получение сессии БД для Celery задач"""
    db = SessionLocal()
    try:
        return db
    finally:
        pass  # Сессия будет закрыта после использования


def _pick(item: dict, *keys: str):
    for key in keys:
        value = item.get(key)
        if value is not None and value != "":
            return value
    return None


def _to_float(value) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _parse_report_date(item: dict, default: date) -> date:
    raw_value = _pick(item, "rrDate", "saleDt", "date_from", "dateFrom", "rr_dt")
    if not raw_value:
        return default
    try:
        return datetime.fromisoformat(str(raw_value).replace("Z", "+00:00")).date()
    except (TypeError, ValueError):
        try:
            return datetime.strptime(str(raw_value)[:10], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return default


def _sync_shop_stats_impl(shop_id: int, task_self=None):
    """
    Внутренняя реализация синхронизации данных магазина из Wildberries API
    
    Выполняет полный цикл обновления данных:
    1. Определение периода синхронизации
    2. Загрузка данных с пагинацией
    3. Bulk UPSERT операция для сохранения данных
    """
    self = task_self
    # Используем with для автоматического закрытия сессии
    with SessionLocal() as db:
        try:
            # Получаем магазин
            shop = db.query(Shop).filter(Shop.id == shop_id).first()
            if not shop:
                logger.error(f"Shop {shop_id} not found")
                return {"status": "error", "message": f"Shop {shop_id} not found"}
            
            if not shop.is_active:
                logger.info(f"Shop {shop_id} is not active, skipping sync")
                return {"status": "skipped", "message": "Shop is not active"}
            
            # Расшифровываем API ключ
            decrypted_api_key = decrypt_token(shop.api_key)
            
            # Определение периода синхронизации
            date_to = datetime.now().date()
            
            if shop.last_sync_at:
                # Если не первый запуск - берем дату последней синхронизации минус 14 дней (overlap)
                date_from = (shop.last_sync_at.date() - timedelta(days=14))
            else:
                # Первый запуск - 90 дней назад
                date_from = date_to - timedelta(days=90)
            
            date_from_str = date_from.isoformat()
            date_to_str = date_to.isoformat()
            
            logger.info(f"Syncing shop {shop_id} from {date_from_str} to {date_to_str}")
            
            # Создаем клиент WB
            client = WBStatsClient(decrypted_api_key)
            
            try:
                # Цикл загрузки данных о продажах с пагинацией
                rrd_id = 0
                total_records = 0
                limit = 100000
                
                # Подготовка SQL для массовой вставки
                upsert_query = text("""
                    INSERT INTO wb_sales_report (
                        rrd_id, shop_id, realizationreport_id, date_from, date_to,
                        nm_id, sa_name, barcode, doc_type_name,
                        retail_amount, ppvz_for_pay, delivery_rub, penalty, commission_percent,
                        created_at, updated_at
                    ) VALUES (
                        :rrd_id, :shop_id, :realizationreport_id, :date_from, :date_to,
                        :nm_id, :sa_name, :barcode, :doc_type_name,
                        :retail_amount, :ppvz_for_pay, :delivery_rub, :penalty, :commission_percent,
                        NOW(), NOW()
                    )
                    ON CONFLICT (rrd_id, shop_id) 
                    DO UPDATE SET
                        realizationreport_id = EXCLUDED.realizationreport_id,
                        date_from = EXCLUDED.date_from,
                        date_to = EXCLUDED.date_to,
                        nm_id = EXCLUDED.nm_id,
                        sa_name = EXCLUDED.sa_name,
                        barcode = EXCLUDED.barcode,
                        doc_type_name = EXCLUDED.doc_type_name,
                        retail_amount = EXCLUDED.retail_amount,
                        ppvz_for_pay = EXCLUDED.ppvz_for_pay,
                        delivery_rub = EXCLUDED.delivery_rub,
                        penalty = EXCLUDED.penalty,
                        commission_percent = EXCLUDED.commission_percent,
                        updated_at = NOW()
                """)

                while True:
                    # Получаем данные с пагинацией
                    sales_data = client.get_sales_report(
                        date_from=date_from_str,
                        date_to=date_to_str,
                        limit=limit,
                        rrdid=int(rrd_id) if rrd_id else 0
                    )
                    
                    if not sales_data:
                        break
                    
                    # Подготовка данных для Bulk Insert
                    batch_params = []
                    for item in sales_data:
                        rrd_id_value = str(_pick(item, "rrdId", "rrd_id") or "")
                        if not rrd_id_value:
                            continue
                        
                        report_date = _parse_report_date(item, date_from)
                        
                        batch_params.append({
                            "rrd_id": rrd_id_value,
                            "shop_id": shop_id,
                            "realizationreport_id": _pick(item, "realizationreport_id", "realizationReportId"),
                            "date_from": report_date,
                            "date_to": report_date,
                            "nm_id": str(_pick(item, "nmId", "nm_id") or ""),
                            "sa_name": _pick(item, "vendorCode", "sa_name", "saName", "supplierArticle"),
                            "barcode": _pick(item, "barcode"),
                            "doc_type_name": _pick(item, "docTypeName", "doc_type_name"),
                            "retail_amount": _to_float(_pick(item, "retailAmount", "retail_amount")),
                            "ppvz_for_pay": _to_float(_pick(item, "forPay", "ppvz_for_pay")),
                            "delivery_rub": _to_float(_pick(item, "deliveryService", "delivery_rub")),
                            "penalty": _to_float(_pick(item, "penalty")),
                            "commission_percent": (
                                _to_float(_pick(item, "commissionPercent", "commission_percent"))
                                if _pick(item, "commissionPercent", "commission_percent") is not None
                                else None
                            ),
                        })

                    # Выполняем массовую вставку батчами по 1000 записей
                    if batch_params:
                        chunk_size = 1000
                        for i in range(0, len(batch_params), chunk_size):
                            chunk = batch_params[i:i + chunk_size]
                            db.execute(upsert_query, chunk)
                        total_records += len(batch_params)
                    
                    # Проверяем, есть ли еще данные для загрузки
                    if len(sales_data) < limit:
                        break
                    
                    # Обновляем rrd_id
                    if sales_data:
                        last_rrd_id = _pick(sales_data[-1], "rrdId", "rrd_id")
                        if last_rrd_id:
                            try:
                                new_rrd_id = int(last_rrd_id)
                                if new_rrd_id != rrd_id:
                                    rrd_id = new_rrd_id
                                else:
                                    break
                            except (ValueError, TypeError):
                                break
                        else:
                            break
                    else:
                        break
                
                # Загружаем данные о хранении
                storage_data = client.get_storage_report(
                    date_from=date_from_str,
                    date_to=date_to_str
                )
                
                upsert_storage_query = text("""
                    INSERT INTO wb_storage (
                        shop_id, date, nm_id, warehouse_name, amount, created_at, updated_at
                    ) VALUES (
                        :shop_id, :date, :nm_id, :warehouse_name, :amount, NOW(), NOW()
                    )
                    ON CONFLICT (date, nm_id, warehouse_name, shop_id)
                    DO UPDATE SET
                        amount = EXCLUDED.amount,
                        updated_at = NOW()
                """)
                
                storage_batch = []
                for item in storage_data:
                    storage_date = date_from
                    if item.get("date"):
                        try:
                            storage_date = datetime.fromisoformat(item["date"].replace("Z", "+00:00")).date()
                        except:
                            pass
                    
                    storage_batch.append({
                        "shop_id": shop_id,
                        "date": storage_date,
                        "nm_id": str(item.get("nm_id", "")),
                        "warehouse_name": item.get("warehouse_name", ""),
                        "amount": float(item.get("amount", 0) or 0),
                    })
                
                if storage_batch:
                    chunk_size = 1000
                    for i in range(0, len(storage_batch), chunk_size):
                        chunk = storage_batch[i:i + chunk_size]
                        db.execute(upsert_storage_query, chunk)
                
                storage_records = len(storage_batch)
                
                # Коммитим изменения
                db.commit()
                
                # Обновляем время последней синхронизации
                shop.last_sync_at = datetime.now()
                db.commit()
                
                logger.info(f"Successfully synced shop {shop_id}: {total_records} sales records, {storage_records} storage records")
                
                return {
                    "status": "success",
                    "shop_id": shop_id,
                    "sales_records": total_records,
                    "storage_records": storage_records,
                    "date_from": date_from_str,
                    "date_to": date_to_str,
                }
                
            except Exception as e:
                db.rollback()
                logger.error(f"Error syncing shop {shop_id}: {str(e)}", exc_info=True)
                if self and hasattr(self, 'retry'):
                    raise self.retry(exc=e)
                else:
                    raise
            finally:
                client.close()
                
        except Exception as e:
            logger.error(f"Fatal error in sync_shop_stats for shop {shop_id}: {str(e)}", exc_info=True)
            raise


# Обертка для Celery (если доступен)
@sync_shop_stats_task
def sync_shop_stats(self, shop_id: int):
    """Обертка для Celery задачи синхронизации магазина"""
    return _sync_shop_stats_impl(shop_id, task_self=self)


# Функция для прямого вызова (без Celery)
def sync_shop_stats_direct(shop_id: int):
    """Прямой вызов синхронизации магазина (без Celery)"""
    return _sync_shop_stats_impl(shop_id, task_self=None)


@sync_all_shops_task
def sync_all_shops():
    """
    Синхронизация всех активных магазинов
    Запускается по расписанию через Celery Beat
    """
    db = get_db()
    try:
        active_shops = db.query(Shop).filter(Shop.is_active == True).all()
        
        logger.info(f"Starting sync for {len(active_shops)} active shops")
        
        for shop in active_shops:
            try:
                # Запускаем задачу синхронизации для каждого магазина асинхронно (если Celery доступен)
                try:
                    from app.celery_app import celery_app
                    if celery_app:
                        sync_shop_stats.delay(shop.id)
                        logger.info(f"Queued sync task for shop {shop.id}")
                    else:
                        # Если Celery не доступен, запускаем синхронно
                        sync_shop_stats_direct(shop.id)
                        logger.info(f"Synced shop {shop.id} synchronously")
                except ImportError:
                    # Если Celery не установлен, запускаем синхронно
                    sync_shop_stats_direct(shop.id)
                    logger.info(f"Synced shop {shop.id} synchronously")
            except Exception as e:
                logger.error(f"Error syncing shop {shop.id}: {str(e)}")
        
        return {
            "status": "success",
            "shops_queued": len(active_shops)
        }
    finally:
        db.close()
