#!/usr/bin/env python3
"""
Проверка результатов синхронизации
"""
import sys
import os
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.sales_data import SalesData

def main():
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    print("=" * 100)
    print(f"Анализ данных в БД за период {date_from} - {date_to}")
    print("=" * 100)
    
    # Все записи
    all_count = db.query(SalesData).filter(
        SalesData.user_id == 1,
        SalesData.sale_dt >= date_from,
        SalesData.sale_dt <= date_to
    ).count()
    
    print(f"\nВсего записей в БД: {all_count}")
    
    # По типам операций
    from sqlalchemy import distinct
    operation_types = db.query(
        SalesData.operation_type,
        func.count(SalesData.id).label('count'),
        func.sum(SalesData.price * SalesData.quantity).label('total')
    ).filter(
        SalesData.user_id == 1,
        SalesData.sale_dt >= date_from,
        SalesData.sale_dt <= date_to
    ).group_by(SalesData.operation_type).all()
    
    print("\nРаспределение по типам операций:")
    print(f"{'Тип операции':<30} {'Количество':<15} {'Сумма':<20}")
    print("-" * 70)
    
    for op_type, count, total in operation_types:
        total_decimal = Decimal(str(total or 0))
        print(f"{op_type or 'NULL':<30} {count:<15} {total_decimal:<20,.2f}")
    
    # Продажи
    sales = db.query(SalesData).filter(
        SalesData.user_id == 1,
        SalesData.sale_dt >= date_from,
        SalesData.sale_dt <= date_to,
        SalesData.operation_type == 'sale'
    ).limit(10).all()
    
    print(f"\nПервые 10 записей продаж:")
    print(f"{'nm_id':<15} {'date':<12} {'price':<15} {'qty':<5} {'total':<15} {'operation_type':<20}")
    print("-" * 100)
    
    for sale in sales:
        total = Decimal(str(sale.price)) * sale.quantity
        print(f"{sale.nm_id:<15} {str(sale.sale_dt):<12} {Decimal(str(sale.price)):<15.2f} {sale.quantity:<5} {total:<15.2f} {sale.operation_type or 'NULL':<20}")
    
    # Проверка цен для nm_id=200589683
    nm_sales = db.query(SalesData).filter(
        SalesData.user_id == 1,
        SalesData.sale_dt >= date_from,
        SalesData.sale_dt <= date_to,
        SalesData.nm_id == '200589683',
        SalesData.operation_type == 'sale'
    ).limit(10).all()
    
    print(f"\nПервые 10 записей для nm_id=200589683:")
    print(f"{'date':<12} {'price':<15} {'qty':<5} {'total':<15} {'operation_type':<20}")
    print("-" * 70)
    
    for sale in nm_sales:
        total = Decimal(str(sale.price)) * sale.quantity
        print(f"{str(sale.sale_dt):<12} {Decimal(str(sale.price)):<15.2f} {sale.quantity:<5} {total:<15.2f} {sale.operation_type or 'NULL':<20}")
    
    db.close()

if __name__ == '__main__':
    main()

