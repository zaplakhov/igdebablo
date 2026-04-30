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
from app.utils.wb_parser import normalize_sales_data, normalize_order_data, classify_operation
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
            sales = await client.get_sales(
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
                       f"date={sample_return.get('date')}, quantity={sample_return.get('quantity')}, "
                       f"priceWithDisc={sample_return.get('priceWithDisc')}, "
                       f"finishedPrice={sample_return.get('finishedPrice')}")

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
            has_price = "priceWithDisc" in sample_sale
            has_commission = "commissionAmount" in sample_sale
            has_delivery = "deliveryRub" in sample_sale
            logger.info(f"WB Sync: Наличие полей в данных - nmId: {has_nm_id}, priceWithDisc: {has_price}, "
                       f"commissionAmount: {has_commission}, deliveryRub: {has_delivery}")
            logger.info(f"WB Sync: Пример первой продажи (первые поля): {dict(list(sample_sale.items())[:10])}")
        else:
            logger.warning(f"WB Sync: ВНИМАНИЕ! API вернул 0 продаж для периода {date_from} - {date_to}")

        # Проверяем, есть ли финансовые данные в первой записи
        if sales and len(sales) > 0:
            first_sale = sales[0]
            has_commission = "commissionAmount" in first_sale or first_sale.get("commissionAmount", 0) != 0
            has_delivery = "deliveryRub" in first_sale or first_sale.get("deliveryRub", 0) != 0
            logger.info(f"WB Sync: Проверка финансовых данных - commissionAmount: {has_commission}, deliveryRub: {has_delivery}")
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
        existing_srids = set(
            db.query(SalesData.srid).filter(
                SalesData.user_id == wb_account.user_id,
                SalesData.wb_account_id == wb_account_id,
                SalesData.srid.isnot(None)
            ).distinct().all()
        )
        existing_srids = {s[0] for s in existing_srids if s[0]}
        logger.info(f"WB Sync: Найдено {len(existing_srids)} существующих srid для быстрой проверки")

        # Подготавливаем данные для bulk вставки
        bulk_insert_data = []
        BULK_BATCH_SIZE = 500  # Размер батча для bulk операций

        for idx, sale in enumerate(sales):
            try:
                # Нормализуем данные
                normalized = normalize_sales_data(
                    sale, cost_prices.get(sale.get("supplierArticle"))
                )

                # Классифицируем операцию
                operation_type = classify_operation(normalized)

                # Логируем первую нормализованную запись с типом операции (расширенное логирование)
                if idx == 0:
                    logger.info(f"WB Sync: Пример нормализованной записи: nm_id={normalized.get('nm_id')}, "
                               f"sale_dt={normalized.get('sale_dt')}, price={normalized.get('price')}, "
                               f"payment_reason={normalized.get('payment_reason')}, "
                               f"document_type={normalized.get('document_type')}, "
                               f"operation_type={operation_type}, "
                               f"return_quantity={normalized.get('return_quantity')}, "
                               f"srid={normalized.get('srid')}")

                # Проверяем, не существует ли уже такая запись
                srid = normalized.get("srid")
                is_existing = False
                existing = None

                if srid and srid in existing_srids:
                    # Проверяем точно через запрос только если srid найден в set
                    existing = db.query(SalesData).filter(
                        SalesData.user_id == wb_account.user_id,
                        SalesData.wb_account_id == wb_account_id,
                        SalesData.srid == srid
                    ).first()
                    if existing:
                        is_existing = True
                elif not srid:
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
                        "operation_type": operation_type,
                        **normalized
                    }
                    bulk_insert_data.append(insert_dict)
                    count += 1
                    # Суммируем для статистики
                    total_commission += float(normalized.get("commission", 0))
                    total_logistics += float(normalized.get("logistics", 0))

                    # Добавляем srid в set для последующих проверок
                    if srid:
                        existing_srids.add(srid)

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
