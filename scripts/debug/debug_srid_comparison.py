#!/usr/bin/env python3
"""
Сравнение SRID между CSV и БД для выявления проблемы
"""
import csv
import sys
import os
from datetime import datetime, date
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import settings

def get_csv_sales(csv_file, date_from, date_to):
    """Получаем продажи из CSV с SRID"""
    sales = []
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f, delimiter=',')
        for row in reader:
            sale_date_str = row.get('Дата продажи', '')
            if not sale_date_str:
                continue
            
            try:
                sale_date = datetime.strptime(sale_date_str, '%Y-%m-%d').date()
            except:
                continue
            
            if sale_date < date_from or sale_date > date_to:
                continue
            
            doc_type = row.get('Тип документа', '')
            payment_reason = row.get('Обоснование для оплаты', '')
            
            if doc_type == 'Продажа' and payment_reason == 'Продажа':
                price_str = row.get('Цена розничная с учетом согласованной скидки', '0')
                quantity_str = row.get('Кол-во', '0')
                srid = row.get('Srid', '')
                nm_id = row.get('Код номенклатуры', '')
                
                try:
                    price = Decimal(price_str.replace(',', '.'))
                    quantity = int(float(quantity_str.replace(',', '.')))
                except:
                    continue
                
                sales.append({
                    'nm_id': nm_id,
                    'srid': srid,
                    'date': sale_date,
                    'price': price,
                    'quantity': quantity,
                    'total': price * quantity
                })
    
    return sales

def get_db_sales(date_from, date_to, user_id=1):
    """Получаем продажи из БД с SRID"""
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    query = text("""
        SELECT 
            nm_id,
            srid,
            sale_dt,
            price,
            quantity,
            price * quantity as total_amount,
            operation_type
        FROM sales_data
        WHERE user_id = :user_id
        AND sale_dt >= :date_from
        AND sale_dt <= :date_to
        AND operation_type = 'sale'
        ORDER BY nm_id, sale_dt
    """)
    
    result = db.execute(query, {
        'user_id': user_id,
        'date_from': date_from,
        'date_to': date_to
    })
    
    sales = []
    for row in result:
        sales.append({
            'nm_id': str(row.nm_id),
            'srid': str(row.srid) if row.srid else '',
            'date': row.sale_dt,
            'price': Decimal(str(row.price)),
            'quantity': row.quantity,
            'total': Decimal(str(row.total_amount))
        })
    
    db.close()
    return sales

def main():
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    csv_file = 'docs/wb_csv.csv'
    csv_sales = get_csv_sales(csv_file, date_from, date_to)
    db_sales = get_db_sales(date_from, date_to)
    
    print("=" * 100)
    print("Сравнение SRID между CSV и БД")
    print("=" * 100)
    
    # Создаем словари по SRID
    csv_by_srid = {s['srid']: s for s in csv_sales if s['srid']}
    db_by_srid = {s['srid']: s for s in db_sales if s['srid']}
    
    # Находим общие SRID
    common_srids = set(csv_by_srid.keys()) & set(db_by_srid.keys())
    
    print(f"\nCSV: {len(csv_sales)} записей продаж, {len(csv_by_srid)} с SRID")
    print(f"БД: {len(db_sales)} записей продаж, {len(db_by_srid)} с SRID")
    print(f"Общих SRID: {len(common_srids)}")
    
    if len(common_srids) > 0:
        print("\n" + "=" * 100)
        print("Сравнение записей с общими SRID:")
        print("=" * 100)
        print(f"{'SRID':<50} {'nm_id':<15} {'CSV цена':<12} {'БД цена':<12} {'CSV total':<12} {'БД total':<12} {'Разница':<12}")
        print("-" * 100)
        
        for srid in list(common_srids)[:20]:  # Первые 20
            csv_sale = csv_by_srid[srid]
            db_sale = db_by_srid[srid]
            diff = csv_sale['total'] - db_sale['total']
            print(f"{srid[:50]:<50} {csv_sale['nm_id']:<15} {csv_sale['price']:<12.2f} {db_sale['price']:<12.2f} {csv_sale['total']:<12.2f} {db_sale['total']:<12.2f} {diff:<12.2f}")
    else:
        print("\n⚠️  НЕТ ОБЩИХ SRID между CSV и БД!")
        print("Это означает, что данные из разных источников или разных периодов.")
        
        # Показываем примеры SRID из CSV и БД
        print("\nПримеры SRID из CSV (первые 10):")
        for i, sale in enumerate(csv_sales[:10], 1):
            print(f"  {i}. nm_id={sale['nm_id']}, srid={sale['srid'][:50]}, price={sale['price']:.2f}, date={sale['date']}")
        
        print("\nПримеры SRID из БД (первые 10):")
        for i, sale in enumerate(db_sales[:10], 1):
            print(f"  {i}. nm_id={sale['nm_id']}, srid={sale['srid'][:50]}, price={sale['price']:.2f}, date={sale['date']}")
    
    # Анализ по nm_id = 200589683
    csv_nm = [s for s in csv_sales if s['nm_id'] == '200589683']
    db_nm = [s for s in db_sales if s['nm_id'] == '200589683']
    
    print("\n" + "=" * 100)
    print("Анализ по nm_id = 200589683:")
    print("=" * 100)
    print(f"CSV: {len(csv_nm)} записей, сумма = {sum(s['total'] for s in csv_nm):,.2f} руб.")
    print(f"БД: {len(db_nm)} записей, сумма = {sum(s['total'] for s in db_nm):,.2f} руб.")
    
    csv_srids_nm = set(s['srid'] for s in csv_nm if s['srid'])
    db_srids_nm = set(s['srid'] for s in db_nm if s['srid'])
    common_nm = csv_srids_nm & db_srids_nm
    
    print(f"Общих SRID для nm_id=200589683: {len(common_nm)}")
    
    if len(common_nm) == 0:
        print("\n⚠️  Для nm_id=200589683 НЕТ ОБЩИХ SRID!")
        print("CSV SRID (первые 5):", list(csv_srids_nm)[:5])
        print("БД SRID (первые 5):", list(db_srids_nm)[:5])

if __name__ == '__main__':
    main()

