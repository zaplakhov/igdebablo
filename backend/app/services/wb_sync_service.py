"""
Сервис для синхронизации данных Wildberries
"""
from sqlalchemy.orm import Session
from datetime import date, datetime
import logging

from app.models.order_data import OrderData
from app.services.wb_client import WildberriesClient
from app.utils.wb_parser import normalize_order_data
from app.services.wb_finance_ledger import record_finance_reconciliation
from app.services.wb_sales_importer import load_cost_price_map, upsert_finance_report_rows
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

        logger.debug(
            "WB Sync: старт синхронизации account_id=%s, user_id=%s, период %s - %s",
            wb_account_id,
            wb_account.user_id,
            date_from,
            date_to,
        )
        async with WildberriesClient(decrypted_api_key) as client:
            sales = await client.get_finance_sales_report(
                date_from.isoformat(), date_to.isoformat()
            )

        logger.debug("WB Sync: API вернуло %s строк продаж", len(sales))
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

        cost_price_map = load_cost_price_map(db, wb_account.user_id)
        result = upsert_finance_report_rows(
            db,
            wb_account=wb_account,
            rows=sales,
            cost_price_map=cost_price_map,
        )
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
                   f"Сохранено новых: {result.inserted}, обновлено существующих: {result.updated}, "
                   f"пропущено (ошибка): {result.skipped_invalid}. "
                   f"Возвратов в API: {len(returns_in_api)}. "
                   f"Суммарные расходы: commission={result.total_commission:.2f}, logistics={result.total_logistics:.2f}")

        return result.inserted + result.updated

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
