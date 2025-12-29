#!/usr/bin/env python3
"""
Тестовый скрипт для проверки применения себестоимости
Пропускает синхронизацию данных и сразу применяет себестоимость к существующим продажам
"""
import sys
from datetime import date, timedelta
from app.database import SessionLocal
from app.models.wb_account import WBAccount
from app.models.sales_data import SalesData
from app.models.cost_price import CostPrice
from decimal import Decimal
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_apply_cost_price(wb_account_id: int, days_back: int = 7):
    """Тест применения себестоимости без синхронизации данных"""
    db = SessionLocal()
    try:
        # Получаем аккаунт
        wb_account = db.query(WBAccount).filter(WBAccount.id == wb_account_id).first()
        if not wb_account:
            logger.error(f"Аккаунт не найден: {wb_account_id}")
            return
        
        date_from = date.today() - timedelta(days=days_back)
        date_to = date.today()
        
        logger.info(f"Тест применения себестоимости для аккаунта {wb_account_id}")
        logger.info(f"Период: {date_from} - {date_to}")
        
        # Получаем все себестоимости пользователя
        cost_prices = db.query(CostPrice).filter(
            CostPrice.user_id == wb_account.user_id
        ).all()
        
        if not cost_prices:
            logger.info("Нет записей себестоимости для применения")
            return
        
        logger.info(f"Найдено {len(cost_prices)} записей себестоимости для применения")
        
        # Диагностическое логирование: примеры SKU из себестоимости
        logger.info(f"Примеры SKU из себестоимости (первые 5): {[str(cp.sku) for cp in cost_prices[:5]]}")
        
        # Получаем новые продажи за период (без себестоимости или с нулевой себестоимостью)
        # Важно: применяем себестоимость только к операциям типа 'sale' (продажи),
        # а не к корректировкам, возвратам и другим операциям
        new_sales = db.query(SalesData).filter(
            SalesData.wb_account_id == wb_account_id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to,
            SalesData.operation_type == 'sale',  # Только продажи
            (SalesData.cost_price.is_(None)) | (SalesData.cost_price == 0)
        ).all()
        
        logger.info(f"Найдено {len(new_sales)} новых продаж без себестоимости")
        
        # Диагностическое логирование: примеры nm_id и sku из продаж
        if new_sales:
            sample_sales = new_sales[:10]
            logger.info(f"Примеры продаж (первые 10):")
            logger.info(f"  nm_id: [{', '.join([str(s.nm_id) for s in sample_sales])}]")
            logger.info(f"  sku: [{', '.join([str(s.sku or 'NULL') for s in sample_sales])}]")
        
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
                logger.info(f"Для SKU '{cp_sku_str}' найдено {len(sales_to_update)} совпадений")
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
        logger.info(f"Применена себестоимость к {updated_count} новым продажам за период")
        logger.info(f"Статистика совпадений: по nm_id={matches_by_nm_id}, по sku={matches_by_sku}")
        
    except Exception as e:
        logger.error(f"Ошибка: {e}", exc_info=True)
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    wb_account_id = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    days_back = int(sys.argv[2]) if len(sys.argv) > 2 else 7
    test_apply_cost_price(wb_account_id, days_back)

