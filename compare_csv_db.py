#!/usr/bin/env python3
"""
Сравнение CSV и БД данных
"""
import csv
import sys
import os
from datetime import datetime, date
from decimal import Decimal
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.sales_data import SalesData

# Читаем CSV
csv_file = 'docs/wb_csv.csv'
csv_sales = []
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
        if sale_date < date(2025, 12, 8) or sale_date > date(2025, 12, 10):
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
            csv_sales.append({
                'nm_id': nm_id,
                'srid': srid,
                'date': sale_date,
                'price': price,
                'quantity': quantity,
                'total': price * quantity
            })

# Читаем БД
db = sessionmaker(bind=create_engine(settings.DATABASE_URL))()
db_sales = db.query(SalesData).filter(
    SalesData.user_id == 1,
    SalesData.sale_dt >= date(2025, 12, 8),
    SalesData.sale_dt <= date(2025, 12, 10),
    SalesData.operation_type == 'sale'
).all()

db_list = []
for s in db_sales:
    db_list.append({
        'nm_id': str(s.nm_id),
        'srid': str(s.srid) if s.srid else '',
        'date': s.sale_dt,
        'price': Decimal(str(s.price)),
        'quantity': s.quantity,
        'total': Decimal(str(s.price)) * s.quantity
    })

print("=" * 110)
print(f"Сравнение CSV и БД за период 2025-12-08 - 2025-12-10")
print("=" * 110)

csv_total = sum(s['total'] for s in csv_sales)
db_total = sum(s['total'] for s in db_list)

print(f'\nCSV: {len(csv_sales)} записей, сумма = {csv_total:,.2f} руб.')
print(f'БД: {len(db_list)} записей, сумма = {db_total:,.2f} руб.')
print(f'Разница: {db_total - csv_total:+,.2f} руб. ({(db_total - csv_total) / csv_total * 100 if csv_total > 0 else 0:+.2f}%)')

# Группируем по nm_id
csv_by_nm = defaultdict(list)
for s in csv_sales:
    csv_by_nm[s['nm_id']].append(s)

db_by_nm = defaultdict(list)
for s in db_list:
    db_by_nm[s['nm_id']].append(s)

print(f'\nСравнение по nm_id:')
print(f'{"nm_id":<15} {"CSV записей":<15} {"CSV сумма":<20} {"БД записей":<15} {"БД сумма":<20} {"Разница":<20}')
print('-' * 110)

for nm_id in sorted(set(list(csv_by_nm.keys()) + list(db_by_nm.keys()))):
    csv_nm = csv_by_nm.get(nm_id, [])
    db_nm = db_by_nm.get(nm_id, [])
    csv_total_nm = sum(s['total'] for s in csv_nm)
    db_total_nm = sum(s['total'] for s in db_nm)
    diff = db_total_nm - csv_total_nm
    if csv_nm or db_nm:
        print(f'{nm_id:<15} {len(csv_nm):<15} {csv_total_nm:<20,.2f} {len(db_nm):<15} {db_total_nm:<20,.2f} {diff:<20,.2f}')

# Проверяем записи с price=0 в БД
zero_price = [s for s in db_list if s['price'] == 0]
print(f'\n⚠️  Записей с price=0 в БД: {len(zero_price)}')

# Проверяем, есть ли nm_id в CSV, которых нет в БД
csv_nm_ids = set(csv_by_nm.keys())
db_nm_ids = set(db_by_nm.keys())
missing_nm_ids = csv_nm_ids - db_nm_ids
extra_nm_ids = db_nm_ids - csv_nm_ids

if missing_nm_ids:
    print(f'\n⚠️  nm_id в CSV, которых нет в БД: {missing_nm_ids}')
    for nm_id in missing_nm_ids:
        csv_nm = csv_by_nm[nm_id]
        total = sum(s['total'] for s in csv_nm)
        print(f'  {nm_id}: {len(csv_nm)} записей, сумма = {total:,.2f} руб.')

if extra_nm_ids:
    print(f'\n⚠️  nm_id в БД, которых нет в CSV: {extra_nm_ids}')

db.close()

