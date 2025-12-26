#!/usr/bin/env python3
"""
Сравнение данных в БД с данными из WB API
"""
import sys
import os
import asyncio
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.wb_account import WBAccount
from app.utils.encryption import decrypt_token
from app.services.wb_client import WildberriesClient

async def get_wb_api_sales(date_from, date_to, api_key):
    """Получаем продажи из WB API"""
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
            
            if doc_type == 'Продажа' and oper_name == 'Продажа':
                sale_date_str = item.get('rr_dt') or item.get('rrDt') or item.get('date') or ''
                if not sale_date_str:
                    continue
                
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
                
                retail_price = item.get('retail_price_withdisc_rub') or item.get('retailPriceWithdiscRub') or item.get('retail_amount') or item.get('retailAmount') or 0
                quantity = item.get('quantity', 1)
                if quantity == 0:
                    quantity = 1
                
                nm_id = str(item.get('nm_id', '') or item.get('nmId', ''))
                srid = str(item.get('odid', '') or item.get('rrd_id', '') or item.get('rrdId', '') or item.get('srid', ''))
                
                sales.append({
                    'nm_id': nm_id,
                    'srid': srid,
                    'date': sale_date,
                    'retail_price_withdisc_rub': Decimal(str(retail_price)),
                    'quantity': int(quantity),
                    'total': Decimal(str(retail_price)) * int(quantity)
                })
        
        return sales

def get_db_sales(date_from, date_to, user_id=1):
    """Получаем продажи из БД"""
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

async def main():
    from datetime import datetime
    
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    print("=" * 100)
    print(f"Сравнение БД vs WB API за период {date_from} - {date_to}")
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
    
    # Получаем данные из WB API
    print("\n🌐 Запрос к WB API...")
    api_sales = await get_wb_api_sales(date_from, date_to, api_key)
    print(f"✅ Получено {len(api_sales)} записей из WB API")
    
    # Получаем данные из БД
    print("\n💾 Запрос к БД...")
    db_sales = get_db_sales(date_from, date_to)
    print(f"✅ Получено {len(db_sales)} записей из БД")
    
    # Сравнение сумм
    print("\n" + "=" * 100)
    print("Сравнение сумм:")
    print("=" * 100)
    
    api_total = sum(s['total'] for s in api_sales)
    db_total = sum(s['total'] for s in db_sales)
    
    print(f"WB API: {api_total:,.2f} руб. ({len(api_sales)} записей)")
    print(f"БД: {db_total:,.2f} руб. ({len(db_sales)} записей)")
    
    diff = db_total - api_total
    diff_percent = (diff / api_total * 100) if api_total > 0 else 0
    print(f"Разница: {diff:+,.2f} руб. ({diff_percent:+.2f}%)")
    
    # Сравнение по nm_id = 200589683
    print("\n" + "=" * 100)
    print("Сравнение по nm_id = 200589683:")
    print("=" * 100)
    
    api_nm = [s for s in api_sales if s['nm_id'] == '200589683']
    db_nm = [s for s in db_sales if s['nm_id'] == '200589683']
    
    api_nm_total = sum(s['total'] for s in api_nm)
    db_nm_total = sum(s['total'] for s in db_nm)
    
    print(f"WB API: {len(api_nm)} записей, сумма = {api_nm_total:,.2f} руб.")
    print(f"БД: {len(db_nm)} записей, сумма = {db_nm_total:,.2f} руб.")
    
    # Сравнение цен за единицу (первые 10 записей)
    print("\n" + "=" * 100)
    print("Сравнение цен за единицу (первые 10 записей для nm_id=200589683):")
    print("=" * 100)
    print(f"{'WB API retail_price':<25} {'WB API qty':<15} {'WB API total':<20} {'БД price':<20} {'БД qty':<15} {'БД total':<20} {'Разница цены':<20}")
    print("-" * 130)
    
    for i in range(min(10, len(api_nm), len(db_nm))):
        api_s = api_nm[i]
        db_s = db_nm[i] if i < len(db_nm) else None
        
        if db_s:
            price_diff = db_s['price'] - api_s['retail_price_withdisc_rub']
            print(f"{api_s['retail_price_withdisc_rub']:<25.2f} {api_s['quantity']:<15} {api_s['total']:<20.2f} {db_s['price']:<20.2f} {db_s['quantity']:<15} {db_s['total']:<20.2f} {price_diff:<20.2f}")
        else:
            print(f"{api_s['retail_price_withdisc_rub']:<25.2f} {api_s['quantity']:<15} {api_s['total']:<20.2f} {'N/A':<20} {'N/A':<15} {'N/A':<20} {'N/A':<20}")
    
    # Проверка: делим ли мы на количество в БД?
    print("\n" + "=" * 100)
    print("Проверка: правильно ли сохранена цена в БД?")
    print("=" * 100)
    
    # Берем первую запись из API и ищем соответствующую в БД по nm_id и дате
    if api_nm and db_nm:
        api_first = api_nm[0]
        db_match = [s for s in db_nm if s['date'] == api_first['date']]
        
        if db_match:
            db_first = db_match[0]
            print(f"API: retail_price_withdisc_rub = {api_first['retail_price_withdisc_rub']:.2f}, quantity = {api_first['quantity']}")
            print(f"БД: price = {db_first['price']:.2f}, quantity = {db_first['quantity']}")
            
            if abs(db_first['price'] - api_first['retail_price_withdisc_rub']) < 0.01:
                print("✅ Цена в БД совпадает с retail_price_withdisc_rub из API - деление НЕ применялось")
            elif abs(db_first['price'] - (api_first['retail_price_withdisc_rub'] / api_first['quantity'])) < 0.01:
                print("❌ Цена в БД = retail_price_withdisc_rub / quantity - применялось деление!")
                print(f"   Ожидалось: {api_first['retail_price_withdisc_rub']:.2f}")
                print(f"   Получили: {db_first['price']:.2f}")
            else:
                print(f"⚠️  Цена в БД отличается от ожидаемой")
                print(f"   API: {api_first['retail_price_withdisc_rub']:.2f}")
                print(f"   БД: {db_first['price']:.2f}")
                print(f"   Разница: {abs(db_first['price'] - api_first['retail_price_withdisc_rub']):.2f}")
    
    db.close()

if __name__ == '__main__':
    asyncio.run(main())

