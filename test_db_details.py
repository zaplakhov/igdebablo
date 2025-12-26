#!/usr/bin/env python3
"""
Детальный анализ данных в БД для диагностики проблемы
"""
import sys
import os
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import settings

def main():
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    # Получаем детальные данные
    query = text("""
        SELECT 
            nm_id,
            srid,
            sale_dt,
            operation_type,
            price,
            quantity,
            price * quantity as total_amount,
            payment_reason,
            document_type,
            delivery_type
        FROM sales_data
        WHERE user_id = 1
        AND sale_dt >= :date_from
        AND sale_dt <= :date_to
        AND operation_type = 'sale'
        ORDER BY nm_id, sale_dt
        LIMIT 50
    """)
    
    result = db.execute(query, {
        'date_from': date_from,
        'date_to': date_to
    })
    
    print("=" * 100)
    print("Первые 50 записей продаж из БД:")
    print("=" * 100)
    print(f"{'nm_id':<15} {'srid':<40} {'date':<12} {'price':<10} {'qty':<5} {'total':<12} {'delivery':<5}")
    print("-" * 100)
    
    total = Decimal(0)
    for i, row in enumerate(result, 1):
        nm_id = row.nm_id
        srid = row.srid or 'N/A'
        sale_dt = str(row.sale_dt)
        price = Decimal(str(row.price))
        quantity = row.quantity
        total_amount = price * quantity
        delivery_type = row.delivery_type or 'N/A'
        
        total += total_amount
        
        print(f"{nm_id:<15} {srid[:40]:<40} {sale_dt:<12} {price:<10.2f} {quantity:<5} {total_amount:<12.2f} {delivery_type:<5}")
        
        if i >= 50:
            break
    
    print("-" * 100)
    print(f"Сумма первых 50 записей: {total:,.2f} руб.")
    
    # Статистика по nm_id = 200589683 (из документации)
    query_nm = text("""
        SELECT 
            COUNT(*) as cnt,
            SUM(price * quantity) as total,
            AVG(price) as avg_price,
            MIN(price) as min_price,
            MAX(price) as max_price
        FROM sales_data
        WHERE user_id = 1
        AND sale_dt >= :date_from
        AND sale_dt <= :date_to
        AND operation_type = 'sale'
        AND nm_id = '200589683'
    """)
    
    result_nm = db.execute(query_nm, {
        'date_from': date_from,
        'date_to': date_to
    }).first()
    
    if result_nm:
        print("\n" + "=" * 100)
        print("Статистика по nm_id = 200589683 (из документации):")
        print("=" * 100)
        print(f"  Количество записей: {result_nm.cnt}")
        print(f"  Сумма продаж: {Decimal(str(result_nm.total or 0)):,.2f} руб.")
        print(f"  Средняя цена: {Decimal(str(result_nm.avg_price or 0)):,.2f} руб.")
        print(f"  Минимальная цена: {Decimal(str(result_nm.min_price or 0)):,.2f} руб.")
        print(f"  Максимальная цена: {Decimal(str(result_nm.max_price or 0)):,.2f} руб.")
        print(f"  Ожидаемая сумма из CSV: 26,927.57 руб.")
        print(f"  Разница: {Decimal(str(result_nm.total or 0)) - Decimal('26927.57'):+,.2f} руб.")
    
    # Проверка распределения цен
    query_prices = text("""
        SELECT 
            price,
            COUNT(*) as cnt,
            SUM(price * quantity) as total
        FROM sales_data
        WHERE user_id = 1
        AND sale_dt >= :date_from
        AND sale_dt <= :date_to
        AND operation_type = 'sale'
        AND nm_id = '200589683'
        GROUP BY price
        ORDER BY cnt DESC
        LIMIT 10
    """)
    
    result_prices = db.execute(query_prices, {
        'date_from': date_from,
        'date_to': date_to
    })
    
    print("\n" + "=" * 100)
    print("Распределение цен для nm_id = 200589683:")
    print("=" * 100)
    print(f"{'Цена':<15} {'Количество':<15} {'Сумма':<15}")
    print("-" * 100)
    for row in result_prices:
        print(f"{Decimal(str(row.price)):<15.2f} {row.cnt:<15} {Decimal(str(row.total)):<15.2f}")
    
    db.close()

if __name__ == '__main__':
    main()

