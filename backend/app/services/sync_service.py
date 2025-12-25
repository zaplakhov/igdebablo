"""
Сервис синхронизации данных из Wildberries
"""
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta
from typing import List, Optional
from app.models.wb_account import WBAccount
from app.models.sales_data import SalesData
from app.models.cost_price import CostPrice
from app.services.wb_client import WildberriesClient
from app.services.commission_service import CommissionService
from app.utils.wb_parser import normalize_sales_data
from app.utils.encryption import decrypt_token
from decimal import Decimal


class SyncService:
    """Сервис для синхронизации данных из Wildberries"""

    @staticmethod
    async def sync_sales_data(
        db: Session,
        wb_account: WBAccount,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None
    ) -> int:
        """
        Синхронизация данных о продажах
        
        Args:
            db: Сессия БД
            wb_account: Аккаунт WB
            date_from: Дата начала (если None, то последние 30 дней)
            date_to: Дата окончания (если None, то сегодня)
            
        Returns:
            Количество синхронизированных записей
        """
        # Устанавливаем даты по умолчанию
        if date_to is None:
            date_to = date.today().isoformat()
        if date_from is None:
            # По умолчанию синхронизируем последние 30 дней
            date_from = (date.today() - timedelta(days=30)).isoformat()

        # Расшифровываем API ключ перед использованием
        decrypted_api_key = decrypt_token(wb_account.api_key)
        
        # Создаем клиент WB
        client = WildberriesClient(decrypted_api_key)
        
        try:
            # Получаем данные о продажах
            sales_data = await client.get_sales(date_from, date_to)
            
            # Получаем себестоимость для пользователя
            # Создаем два словаря: по sku (может быть nm_id или supplierArticle) и по nm_id отдельно
            cost_prices_by_sku = {}
            cost_prices_by_nm_id = {}
            for cp in db.query(CostPrice).filter(
                CostPrice.user_id == wb_account.user_id
            ).all():
                cost_prices_by_sku[cp.sku] = cp.cost_price
                # Если sku выглядит как nm_id (число), добавляем в отдельный словарь
                try:
                    # Пробуем преобразовать в число - если получилось, это nm_id
                    int(cp.sku)
                    cost_prices_by_nm_id[cp.sku] = cp.cost_price
                except ValueError:
                    # Не число - это supplierArticle
                    pass

            synced_count = 0

            for item in sales_data:
                # Получаем себестоимость
                # Сначала пытаемся найти по nmId (если в CSV загружены nm_id)
                nm_id = str(item.get("nmId", ""))
                supplier_article = item.get("supplierArticle", "")
                
                # Ищем себестоимость: сначала по nm_id, потом по supplierArticle
                cost_price = None
                if nm_id and nm_id in cost_prices_by_nm_id:
                    cost_price = cost_prices_by_nm_id[nm_id]
                elif supplier_article and supplier_article in cost_prices_by_sku:
                    cost_price = cost_prices_by_sku[supplier_article]
                elif nm_id and nm_id in cost_prices_by_sku:
                    # Fallback: может быть nm_id сохранен как обычный sku
                    cost_price = cost_prices_by_sku[nm_id]
                
                # Нормализуем данные
                parsed = normalize_sales_data(item, cost_price)
                
                # Если комиссия не пришла из API или равна 0, используем справочник
                commission_from_api = parsed.get("commission", Decimal(0))
                if commission_from_api == 0 or commission_from_api is None:
                    category_name = parsed.get("category")
                    price = parsed.get("price", Decimal(0))
                    if category_name and price > 0:
                        calculated_commission = CommissionService.get_or_calculate_commission(
                            db, category_name, price, commission_from_api
                        )
                        parsed["commission"] = calculated_commission
                        # Пересчитываем прибыль, ROI и маржу, если есть себестоимость
                        if cost_price:
                            quantity = parsed.get("quantity", 1)
                            total_cost = cost_price * quantity
                            logistics = parsed.get("logistics", Decimal(0))
                            profit = (price * quantity) - total_cost - calculated_commission - logistics
                            parsed["profit"] = profit
                            if total_cost > 0:
                                parsed["roi"] = (profit / total_cost) * 100
                            if price > 0:
                                parsed["margin"] = (profit / (price * quantity)) * 100

                # Проверяем, существует ли уже такая запись
                existing = db.query(SalesData).filter(
                    SalesData.user_id == wb_account.user_id,
                    SalesData.wb_account_id == wb_account.id,
                    SalesData.nm_id == parsed["nm_id"],
                    SalesData.sale_dt == parsed["sale_dt"]
                ).first()

                if existing:
                    # Обновляем существующую запись
                    existing.price = parsed["price"]
                    existing.quantity = parsed["quantity"]
                    existing.commission = parsed["commission"]
                    existing.logistics = parsed["logistics"]
                    existing.delivery_rub = parsed.get("delivery_rub", 0)
                    existing.cost_price = parsed.get("cost_price")
                    existing.profit = parsed.get("profit")
                    existing.roi = parsed.get("roi")
                    existing.margin = parsed.get("margin")
                    existing.category = parsed.get("category")
                    existing.brand = parsed.get("brand")
                    existing.delivery_type = parsed.get("delivery_type")
                else:
                    # Создаем новую запись
                    new_sale = SalesData(
                        user_id=wb_account.user_id,
                        wb_account_id=wb_account.id,
                        **parsed
                    )
                    db.add(new_sale)
                    synced_count += 1

            # Обновляем время последней синхронизации
            wb_account.last_sync_at = datetime.utcnow()
            db.commit()

            return synced_count

        finally:
            await client.close()

