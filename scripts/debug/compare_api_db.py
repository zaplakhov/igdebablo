#!/usr/bin/env python3
"""
Сравнение данных из прямого запроса к API с данными в БД
"""
import sys
import os
import asyncio
from datetime import date
from decimal import Decimal
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.wb_account import WBAccount
from app.models.sales_data import SalesData
from app.utils.encryption import decrypt_token
from app.services.wb_client import WildberriesClient

async def get_api_sales(date_from, date_to, api_key):
    """Получаем продажи из API"""
    async with WildberriesClient(api_key) as client:
        report = await client.get_report_detail_by_period(
            date_from.isoformat(),
            date_to.isoformat(),
            limit=100000,
            rrdid=0
        )
        
        if isinstance(report, list):
            data = report
        elif isinstance(report, dict):
            data = report.get('data', [])
            if not isinstance(data, list):
                data = []
        else:
            data = []
        
        sales = []
        for item in data:
            doc_type = item.get('doc_type_name', '') or item.get('docTypeName', '')
            oper_name = item.get('supplier_oper_name', '') or item.get('supplierOperName', '')
            retail_price = item.get('retail_price_withdisc_rub') or item.get('retailPriceWithdiscRub') or 0
            
            if doc_type == 'Продажа' and oper_name == 'Продажа' and retail_price and float(retail_price) > 0:
                sale_date_str = item.get('rr_dt') or item.get('rrDt') or ''
                try:
                    if isinstance(sale_date_str, str):
                        if 'T' in sale_date_str:
                            sale_date = datetime.fromisoformat(sale_date_str.replace('Z', '+00:00')).date()
                        else:
                            sale_date = datetime.strptime(sale_date_str, '%Y-%m-%d').date()
                    else:
                        continue
                except:
                    continue
                
                if sale_date < date_from or sale_date > date_to:
                    continue
                
                quantity = item.get('quantity', 1)
                if quantity == 0:
                    quantity = 1
                
                nm_id = str(item.get('nm_id', '') or item.get('nmId', ''))
                srid = str(item.get('odid', '') or item.get('rrd_id', '') or item.get('rrdId', '') or item.get('srid', ''))
                
                sales.append({
                    'nm_id': nm_id,
                    'srid': srid,
                    'date': sale_date,
                    'retail_price': Decimal(str(retail_price)),
                    'quantity': int(quantity),
                    'total': Decimal(str(retail_price)) * int(quantity)
                })
        
        return sales

def get_db_sales(date_from, date_to, user_id=1):
    """Получаем продажи из БД"""
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    sales = db.query(SalesData).filter(
        SalesData.user_id == user_id,
        SalesData.sale_dt >= date_from,
        SalesData.sale_dt <= date_to,
        SalesData.operation_type == 'sale'
    ).all()
    
    result = []
    for s in sales:
        result.append({
            'nm_id': str(s.nm_id),
            'srid': str(s.srid) if s.srid else '',
            'date': s.sale_dt,
            'price': Decimal(str(s.price)),
            'quantity': s.quantity,
            'total': Decimal(str(s.price)) * s.quantity
        })
    
    db.close()
    return result

async def main():
    from datetime import datetime
    
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    print("=" * 100)
    print(f"Сравнение API и БД за период {date_from} - {date_to}")
    print("=" * 100)
    
    # Получаем API ключ
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    wb_account = db.query(WBAccount).filter(
        WBAccount.user_id == 1,
        WBAccount.is_active == True
    ).first()
    
    if not wb_account:
        print("❌ Не найден активный WB аккаунт")
        db.close()
        return
    
    api_key = decrypt_token(wb_account.api_key)
    db.close()
    
    # Получаем данные
    print("\n🌐 Запрос к WB API...")
    api_sales = await get_api_sales(date_from, date_to, api_key)
    print(f"✅ Получено {len(api_sales)} записей из API")
    
    print("\n💾 Запрос к БД...")
    db_sales = get_db_sales(date_from, date_to)
    print(f"✅ Получено {len(db_sales)} записей из БД")
    
    # Сравнение сумм
    api_total = sum(s['total'] for s in api_sales)
    db_total = sum(s['total'] for s in db_sales)
    
    print("\n" + "=" * 100)
    print("Сравнение сумм:")
    print("=" * 100)
    print(f"WB API: {api_total:,.2f} руб. ({len(api_sales)} записей)")
    print(f"БД: {db_total:,.2f} руб. ({len(db_sales)} записей)")
    print(f"Разница: {db_total - api_total:+,.2f} руб. ({(db_total - api_total) / api_total * 100 if api_total > 0 else 0:+.2f}%)")
    
    # Сравнение по nm_id = 200589683
    api_nm = [s for s in api_sales if s['nm_id'] == '200589683']
    db_nm = [s for s in db_sales if s['nm_id'] == '200589683']
    
    api_nm_total = sum(s['total'] for s in api_nm)
    db_nm_total = sum(s['total'] for s in db_nm)
    
    print("\n" + "=" * 100)
    print("Сравнение по nm_id = 200589683:")
    print("=" * 100)
    print(f"WB API: {len(api_nm)} записей, сумма = {api_nm_total:,.2f} руб.")
    print(f"БД: {len(db_nm)} записей, сумма = {db_nm_total:,.2f} руб.")
    print(f"Разница: {db_nm_total - api_nm_total:+,.2f} руб.")
    
    # Проверяем, есть ли записи в API, которых нет в БД
    api_by_key = {(s['nm_id'], s['date'], s['srid']) for s in api_sales}
    db_by_key = {(s['nm_id'], s['date'], s['srid']) for s in db_sales}
    
    missing_in_db = api_by_key - db_by_key
    extra_in_db = db_by_key - api_by_key
    
    print(f"\nЗаписей в API, которых нет в БД: {len(missing_in_db)}")
    print(f"Записей в БД, которых нет в API: {len(extra_in_db)}")
    
    if missing_in_db:
        print("\nПримеры записей из API, которых нет в БД:")
        for i, key in enumerate(list(missing_in_db)[:5], 1):
            nm_id, sale_date, srid = key
            api_sale = next((s for s in api_sales if (s['nm_id'], s['date'], s['srid']) == key), None)
            if api_sale:
                print(f"  {i}. nm_id={nm_id}, date={sale_date}, srid={srid[:30]}, price={api_sale['retail_price']}, qty={api_sale['quantity']}, total={api_sale['total']}")

if __name__ == '__main__':
    asyncio.run(main())

