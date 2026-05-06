"""
Сервис для синхронизации данных Wildberries
"""
from sqlalchemy.orm import Session
from datetime import date, datetime
from typing import List, Dict
import logging

from app.models.sales_data import SalesData
from app.models.order_data import OrderData
from app.models.cost_price import CostPrice
from app.services.wb_client import WildberriesClient
from app.utils.wb_parser import normalize_order_data
from app.services.wb_finance_ledger import normalize_finance_report_row, record_finance_reconciliation
from app.utils.encryption import decrypt_token
from app.repositories.wb_repository import WBRepository

logger = logging.getLogger(__name__)


class WBSyncService:
    """Сервис для синхронизации данных WB"""

    @staticmethod
    async def sync_sales_data(
        db: Session,
        wb_account_id: int,
        date_from: date,
        date_to: date,
    ) -> int:
        """
        Синхронизация данных о продажах из WB API

        Args:
            db: Сессия БД
            wb_account_id: ID аккаунта WB
            date_from: Дата начала периода
            date_to: Дата окончания периода

        Returns:
            Количество синхронизированных записей
        """
        # Получаем аккаунт через репозиторий
        wb_account = WBRepository.get_account_by_id(db, wb_account_id)
        if not wb_account:
            from fastapi import HTTPException, status
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Аккаунт WB не найден"
            )

        # Расшифровываем API ключ перед использованием
        decrypted_api_key = decrypt_token(wb_account.api_key)

        print(f"[WB SYNC DEBUG] Starting sync for account {wb_account_id}, user {wb_account.user_id}, period {date_from} - {date_to}")
        async with WildberriesClient(decrypted_api_key) as client:
            sales = await client.get_finance_sales_report(
                date_from.isoformat(), date_to.isoformat()
            )

        print(f"[WB SYNC DEBUG] Received {len(sales)} sales from API")
        logger.info(f"WB Sync: Получено {len(sales)} продаж от API для периода {date_from} - {date_to}")

        # Проверяем наличие возвратов в данных от API
        returns_in_api = []
        for sale in sales:
            quantity = sale.get("quantity", 1)
            if isinstance(quantity, (int, float)) and quantity < 0:
                returns_in_api.append(sale)

        logger.info(f"WB Sync: Найдено {len(returns_in_api)} возвратов в данных от API")
        if len(returns_in_api) > 0:
            sample_return = returns_in_api[0]
            logger.info(f"WB Sync: Пример возврата из API: nmId={sample_return.get('nmId')}, "
                       f"saleDt={sample_return.get('saleDt')}, quantity={sample_return.get('quantity')}, "
                       f"retailPriceWithDisc={sample_return.get('retailPriceWithDisc')}, "
                       f"forPay={sample_return.get('forPay')}")

        # Детальная диагностика полученных данных
        if sales and len(sales) > 0:
            # Проверяем диапазон дат в полученных данных
            dates_in_sales = []
            for sale in sales[:20]:  # Проверяем первые 20
                sale_date = sale.get("date", "")
                if sale_date:
                    dates_in_sales.append(sale_date)
            if dates_in_sales:
                logger.info(f"WB Sync: Примеры дат в полученных продажах: {dates_in_sales[:10]}")

            # Проверяем наличие ключевых полей
            sample_sale = sales[0]
            has_nm_id = "nmId" in sample_sale
            has_price = "retailPriceWithDisc" in sample_sale
            has_commission = "ppvzSalesCommission" in sample_sale or "forPay" in sample_sale
            has_delivery = "deliveryService" in sample_sale
            logger.info(f"WB Sync: Наличие полей в данных - nmId: {has_nm_id}, retailPriceWithDisc: {has_price}, "
                       f"ppvzSalesCommission/forPay: {has_commission}, deliveryService: {has_delivery}")
            logger.info(f"WB Sync: Пример первой продажи (первые поля): {dict(list(sample_sale.items())[:10])}")
        else:
            logger.warning(f"WB Sync: ВНИМАНИЕ! API вернул 0 продаж для периода {date_from} - {date_to}")

        # Проверяем, есть ли финансовые данные в первой записи
        if sales and len(sales) > 0:
            first_sale = sales[0]
            has_commission = "ppvzSalesCommission" in first_sale or first_sale.get("forPay", 0) != 0
            has_delivery = "deliveryService" in first_sale or first_sale.get("deliveryService", 0) != 0
            logger.info(f"WB Sync: Проверка финансовых данных - ppvzSalesCommission/forPay: {has_commission}, deliveryService: {has_delivery}")
            if not has_commission and not has_delivery:
                logger.warning(f"WB Sync: ВНИМАНИЕ! Финансовые данные отсутствуют. "
                             f"Возможно, у токена нет прав на финансовые данные. "
                             f"Поля первой записи: {list(first_sale.keys())}")

        # Получаем себестоимость для всех SKU пользователя
        cost_prices = {
            cp.sku: cp.cost_price
            for cp in db.query(CostPrice).filter(
                CostPrice.user_id == wb_account.user_id
            ).all()
        }

        # Сохраняем данные в БД с использованием bulk операций
        count = 0
        skipped_existing = 0
        skipped_invalid = 0
        updated_existing = 0
        total_commission = 0
        total_logistics = 0
        returns_saved = 0

        # Проверяем, сколько записей уже есть в БД для этого периода
        existing_count = db.query(SalesData).filter(
            SalesData.user_id == wb_account.user_id,
            SalesData.wb_account_id == wb_account_id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to,
        ).count()
        print(f"[WB SYNC DEBUG] Existing records in DB: {existing_count}")
        logger.info(f"WB Sync: В БД уже есть {existing_count} записей для периода {date_from} - {date_to}")

        # Получаем существующие srid для быстрой проверки (оптимизация)
        existing_wb_rrd_ids = set(
            db.query(SalesData.wb_rrd_id).filter(
                SalesData.user_id == wb_account.user_id,
                SalesData.wb_account_id == wb_account_id,
                SalesData.wb_rrd_id.isnot(None)
            ).distinct().all()
        )
        existing_wb_rrd_ids = {s[0] for s in existing_wb_rrd_ids if s[0]}
        logger.info(f"WB Sync: Найдено {len(existing_wb_rrd_ids)} существующих wb_rrd_id для быстрой проверки")

        # Подготавливаем данные для bulk вставки
        bulk_insert_data = []
        BULK_BATCH_SIZE = 500  # Размер батча для bulk операций

        for idx, sale in enumerate(sales):
            try:
                normalized = normalize_finance_report_row(
                    sale,
                    cost_prices.get(sale.get("vendorCode")) or cost_prices.get(str(sale.get("nmId") or "")),
                )
                operation_type = normalized.get("operation_type")

                # Логируем первую нормализованную запись с типом операции (расширенное логирование)
                if idx == 0:
                    logger.info(f"WB Sync: Пример нормализованной записи: nm_id={normalized.get('nm_id')}, "
                               f"sale_dt={normalized.get('sale_dt')}, price={normalized.get('price')}, "
                               f"payment_reason={normalized.get('payment_reason')}, "
                               f"document_type={normalized.get('document_type')}, "
                               f"operation_type={operation_type}, "
                               f"return_quantity={normalized.get('return_quantity')}, "
                               f"srid={normalized.get('srid')}, "
                               f"wb_rrd_id={normalized.get('wb_rrd_id')}")

                # Проверяем, не существует ли уже такая запись
                srid = normalized.get("srid")
                wb_rrd_id = normalized.get("wb_rrd_id")
                is_existing = False
                existing = None

                if wb_rrd_id and wb_rrd_id in existing_wb_rrd_ids:
                    # Проверяем точно через запрос только если wb_rrd_id найден в set
                    existing = db.query(SalesData).filter(
                        SalesData.user_id == wb_account.user_id,
                        SalesData.wb_account_id == wb_account_id,
                        SalesData.wb_rrd_id == wb_rrd_id
                    ).first()
                    if existing:
                        is_existing = True
                elif not wb_rrd_id:
                    # Fallback на старую логику если нет srid
                    existing = db.query(SalesData).filter(
                        SalesData.user_id == wb_account.user_id,
                        SalesData.wb_account_id == wb_account_id,
                        SalesData.nm_id == normalized["nm_id"],
                        SalesData.sale_dt == normalized["sale_dt"],
                    ).first()
                    if existing:
                        is_existing = True

                if not is_existing:
                    # Подготавливаем данные для bulk вставки
                    insert_dict = {
                        "user_id": wb_account.user_id,
                        "wb_account_id": wb_account_id,
                        **normalized
                    }
                    bulk_insert_data.append(insert_dict)
                    count += 1
                    # Суммируем для статистики
                    total_commission += float(normalized.get("commission", 0))
                    total_logistics += float(normalized.get("logistics", 0))

                    # Добавляем srid в set для последующих проверок
                    if wb_rrd_id:
                        existing_wb_rrd_ids.add(wb_rrd_id)

                    # Выполняем bulk вставку батчами
                    if len(bulk_insert_data) >= BULK_BATCH_SIZE:
                        try:
                            db.bulk_insert_mappings(SalesData, bulk_insert_data)
                            db.commit()
                            logger.info(f"WB Sync: Bulk вставка {len(bulk_insert_data)} записей (всего обработано: {count})")
                            bulk_insert_data = []
                        except Exception as e:
                            db.rollback()
                            logger.error(f"WB Sync: Ошибка bulk вставки: {e}")
                            # Fallback на обычную вставку при ошибке
                            for item in bulk_insert_data:
                                try:
                                    sales_data = SalesData(**item)
                                    db.add(sales_data)
                                except:
                                    pass
                            db.commit()
                            bulk_insert_data = []
                else:
                    if existing:
                        for field_name, field_value in normalized.items():
                            if field_name in {"cost_price", "profit", "roi", "margin"} and field_value is None:
                                continue
                            setattr(existing, field_name, field_value)
                        existing.operation_type = operation_type
                        updated_existing += 1
                    skipped_existing += 1
            except Exception as e:
                skipped_invalid += 1
                logger.warning(f"WB Sync: Ошибка обработки продажи {idx}: {e}, данные: {dict(list(sale.items())[:5])}")
                continue

        # Вставляем оставшиеся записи
        if bulk_insert_data:
            try:
                db.bulk_insert_mappings(SalesData, bulk_insert_data)
                db.commit()
                logger.info(f"WB Sync: Финальная bulk вставка {len(bulk_insert_data)} записей")
            except Exception as e:
                db.rollback()
                logger.error(f"WB Sync: Ошибка финальной bulk вставки: {e}")
                # Fallback на обычную вставку
                for item in bulk_insert_data:
                    try:
                        sales_data = SalesData(**item)
                        db.add(sales_data)
                    except:
                        pass
                db.commit()

        # Обновляем время последней синхронизации
        wb_account.last_sync_at = datetime.utcnow()
        db.commit()

        try:
            reconciliation = record_finance_reconciliation(
                db,
                wb_account_id=wb_account_id,
                date_from=date_from,
                date_to=date_to,
                api_rows=sales,
            )
            logger.info(
                "WB Sync: finance reconciliation status=%s для account_id=%s, период %s - %s",
                reconciliation.status,
                wb_account_id,
                date_from,
                date_to,
            )
        except Exception as e:
            logger.warning(f"WB Sync: Ошибка записи finance reconciliation (не критично): {e}", exc_info=True)

        # Инвалидируем кэш KPI для пользователя после синхронизации
        try:
            from app.utils.cache import invalidate_kpi_cache
            invalidate_kpi_cache(wb_account.user_id, wb_account_id)
            logger.info(f"WB Sync: Кэш KPI инвалидирован для user_id={wb_account.user_id}")
        except Exception as e:
            logger.warning(f"WB Sync: Ошибка инвалидации кэша (не критично): {e}")

        logger.info(f"WB Sync: Обработано {len(sales)} продаж. "
                   f"Сохранено новых: {count}, обновлено существующих: {updated_existing}, пропущено (уже есть): {skipped_existing}, "
                   f"пропущено (ошибка): {skipped_invalid}. "
                   f"Возвратов в API: {len(returns_in_api)}, возвратов сохранено: {returns_saved}. "
                   f"Суммарные расходы: commission={total_commission:.2f}, logistics={total_logistics:.2f}")

        print(f"[WB SYNC DEBUG] FINISHED: processed={len(sales)}, saved={count}, updated={updated_existing}, skipped={skipped_existing}, invalid={skipped_invalid}")
        return count + updated_existing

    @staticmethod
    async def sync_orders_data(
        db: Session,
        wb_account_id: int,
        date_from: date,
        date_to: date,
    ) -> int:
        """
        Синхронизация данных о заказах из WB API
        """
        wb_account = WBRepository.get_account_by_id(db, wb_account_id)
        if not wb_account:
            return 0

        api_key = decrypt_token(wb_account.api_key)
        client = WildberriesClient(api_key)

        try:
            date_from_str = date_from.isoformat()
            date_to_str = date_to.isoformat()

            orders = await client.get_orders(date_from_str, date_to_str)
            logger.info(f"WB Sync Orders: Получено {len(orders)} записей от API")

            # Получаем существующие srid для заказов
            existing_srids = set(
                db.query(OrderData.srid).filter(
                    OrderData.wb_account_id == wb_account_id
                ).distinct().all()
            )
            existing_srids = {s[0] for s in existing_srids if s[0]}

            count = 0
            bulk_data = []

            for order in orders:
                normalized = normalize_order_data(order)
                srid = normalized.get("srid")

                if srid and srid in existing_srids:
                    continue

                bulk_data.append({
                    "user_id": wb_account.user_id,
                    "wb_account_id": wb_account_id,
                    **normalized
                })
                count += 1
                if srid:
                    existing_srids.add(srid)

                if len(bulk_data) >= 500:
                    db.bulk_insert_mappings(OrderData, bulk_data)
                    db.commit()
                    bulk_data = []

            if bulk_data:
                db.bulk_insert_mappings(OrderData, bulk_data)
                db.commit()

            logger.info(f"WB Sync Orders: Синхронизировано {count} новых заказов")
            return count
        except Exception as e:
            logger.error(f"WB Sync Orders Error: {e}")
            db.rollback()
            return 0
        finally:
            await client.session.aclose()
