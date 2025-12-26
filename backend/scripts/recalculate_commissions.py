#!/usr/bin/env python3
"""
Скрипт для пересчета комиссий в существующих записях продаж из справочника
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from decimal import Decimal
from app.database import SessionLocal
from app.models.sales_data import SalesData
from app.services.commission_service import CommissionService

def main():
    """Пересчет комиссий в существующих записях"""
    db: Session = SessionLocal()
    
    try:
        print("🔄 Начинаю пересчет комиссий из справочника...")
        print()
        
        # Находим все продажи с commission = 0 и категорией
        sales_to_update = db.query(SalesData).filter(
            SalesData.commission == 0,
            SalesData.category.isnot(None),
            SalesData.price > 0
        ).all()
        
        print(f"📊 Найдено продаж для обновления: {len(sales_to_update)}")
        print()
        
        updated_count = 0
        not_found_count = 0
        
        for sale in sales_to_update:
            # Получаем комиссию из справочника
            calculated_commission = CommissionService.get_or_calculate_commission(
                db, sale.category, sale.price, Decimal(0)
            )
            
            if calculated_commission > 0:
                # Комиссия рассчитывается на единицу товара, умножаем на количество
                total_commission = calculated_commission * sale.quantity
                sale.commission = total_commission
                
                # Пересчитываем прибыль, ROI и маржу, если есть себестоимость
                if sale.cost_price:
                    total_cost = sale.cost_price * sale.quantity
                    logistics = sale.logistics or Decimal(0)
                    profit = (sale.price * sale.quantity) - total_cost - total_commission - logistics
                    sale.profit = profit
                    if total_cost > 0:
                        sale.roi = (profit / total_cost) * 100
                    if sale.price > 0:
                        sale.margin = (profit / (sale.price * sale.quantity)) * 100
                
                updated_count += 1
            else:
                not_found_count += 1
        
        db.commit()
        
        print(f"✅ Обновлено записей: {updated_count}")
        if not_found_count > 0:
            print(f"⚠️  Не найдено комиссий в справочнике: {not_found_count}")
        print()
        
        # Показываем статистику
        total_sales = db.query(SalesData).count()
        sales_with_commission = db.query(SalesData).filter(SalesData.commission > 0).count()
        print(f"📊 Статистика:")
        print(f"   Всего продаж: {total_sales}")
        print(f"   С комиссиями: {sales_with_commission} ({sales_with_commission/total_sales*100:.1f}%)")
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    main()



