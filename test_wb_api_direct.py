#!/usr/bin/env python3
"""
Скрипт для прямого запроса к WB API и сравнения с CSV данными
"""
import csv
import sys
import os
import asyncio
from datetime import datetime, date
from decimal import Decimal
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.wb_account import WBAccount
from app.utils.encryption import decrypt_token
from app.services.wb_client import WildberriesClient

def get_csv_sales(csv_file, date_from, date_to):
    """Получаем продажи из CSV"""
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

async def get_wb_api_sales(date_from, date_to, api_key):
    """Получаем продажи напрямую из WB API"""
    async with WildberriesClient(api_key) as client:
        # Используем get_report_detail_by_period для получения всех данных
        report = await client.get_report_detail_by_period(
            date_from.isoformat(),
            date_to.isoformat(),
            limit=100000,
            rrdid=0
        )
        
        # API может вернуть список или словарь
        if isinstance(report, list):
            data = report
        elif isinstance(report, dict):
            data = report.get('data', [])
            if not isinstance(data, list):
                data = []
        else:
            data = []
        
        # Фильтруем только продажи
        sales = []
        for item in data:
            # Проверяем тип операции
            doc_type = item.get('doc_type_name', '') or item.get('docTypeName', '')
            oper_name = item.get('supplier_oper_name', '') or item.get('supplierOperName', '')
            
            # Продажа: doc_type_name = "Продажа" и supplier_oper_name = "Продажа"
            if doc_type == 'Продажа' and oper_name == 'Продажа':
                # Получаем дату продажи
                sale_date_str = item.get('rr_dt') or item.get('rrDt') or item.get('date') or ''
                if not sale_date_str:
                    continue
                
                try:
                    # Парсим дату (может быть в разных форматах)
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
                
                # Получаем ключевые поля
                retail_price = item.get('retail_price_withdisc_rub') or item.get('retailPriceWithdiscRub') or item.get('retail_amount') or item.get('retailAmount') or 0
                quantity = item.get('quantity', 1)
                if quantity == 0:
                    quantity = 1
                
                nm_id = str(item.get('nm_id', '') or item.get('nmId', ''))
                srid = str(item.get('odid', '') or item.get('rrd_id', '') or item.get('rrdId', '') or '')
                
                sales.append({
                    'nm_id': nm_id,
                    'srid': srid,
                    'date': sale_date,
                    'retail_price_withdisc_rub': Decimal(str(retail_price)),
                    'quantity': int(quantity),
                    'raw_item': item  # Сохраняем весь объект для анализа
                })
        
        return sales

async def main():
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    print("=" * 100)
    print(f"Диагностика WB API vs CSV за период {date_from} - {date_to}")
    print("=" * 100)
    
    # Получаем API ключ из БД
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    wb_account = db.query(WBAccount).filter(
        WBAccount.user_id == 1,
        WBAccount.is_active == True
    ).first()
    
    if not wb_account:
        print("❌ Не найден активный WB аккаунт для user_id=1")
        db.close()
        return
    
    api_key = decrypt_token(wb_account.api_key)
    print(f"✅ Найден WB аккаунт ID={wb_account.id}, seller_id={wb_account.seller_id}")
    
    # Получаем данные из CSV
    csv_file = 'docs/wb_csv.csv'
    if not os.path.exists(csv_file):
        print(f"❌ Файл {csv_file} не найден")
        db.close()
        return
    
    csv_sales = get_csv_sales(csv_file, date_from, date_to)
    print(f"\n📊 CSV данные:")
    print(f"  Продажи: {len(csv_sales)} записей")
    csv_total = sum(s['total'] for s in csv_sales)
    print(f"  Сумма продаж: {csv_total:,.2f} руб.")
    
    # Получаем данные из WB API
    print(f"\n🌐 Запрос к WB API...")
    try:
        api_sales = await get_wb_api_sales(date_from, date_to, api_key)
        print(f"✅ Получено {len(api_sales)} записей продаж из WB API")
    except Exception as e:
        print(f"❌ Ошибка при запросе к WB API: {e}")
        import traceback
        traceback.print_exc()
        db.close()
        return
    
    # Анализ полей из первой записи API
    if api_sales:
        print("\n" + "=" * 100)
        print("Анализ первой записи из WB API:")
        print("=" * 100)
        first_item = api_sales[0]['raw_item']
        print(f"Доступные поля ({len(first_item)} полей):")
        for key in sorted(first_item.keys()):
            value = first_item[key]
            if isinstance(value, (int, float)):
                print(f"  {key}: {value}")
            elif isinstance(value, str) and len(value) < 100:
                print(f"  {key}: {value}")
            else:
                print(f"  {key}: <{type(value).__name__}>")
        
        print("\nКлючевые поля первой записи:")
        first_sale = api_sales[0]
        print(f"  nm_id: {first_sale['nm_id']}")
        print(f"  srid: {first_sale['srid']}")
        print(f"  date: {first_sale['date']}")
        print(f"  retail_price_withdisc_rub: {first_sale['retail_price_withdisc_rub']}")
        print(f"  quantity: {first_sale['quantity']}")
        print(f"  retail_price_withdisc_rub × quantity: {first_sale['retail_price_withdisc_rub'] * first_sale['quantity']}")
    
    # Сравнение сумм
    print("\n" + "=" * 100)
    print("Сравнение сумм продаж:")
    print("=" * 100)
    
    # Считаем сумму из API (retail_price_withdisc_rub × quantity)
    api_total_with_multiply = sum(s['retail_price_withdisc_rub'] * s['quantity'] for s in api_sales)
    print(f"WB API (retail_price_withdisc_rub × quantity): {api_total_with_multiply:,.2f} руб.")
    
    # Считаем сумму из API (только retail_price_withdisc_rub, без умножения)
    api_total_raw = sum(s['retail_price_withdisc_rub'] for s in api_sales)
    print(f"WB API (только retail_price_withdisc_rub, без умножения): {api_total_raw:,.2f} руб.")
    
    print(f"CSV (цена × количество): {csv_total:,.2f} руб.")
    
    # Сравнение
    diff_multiply = api_total_with_multiply - csv_total
    diff_multiply_percent = (diff_multiply / csv_total * 100) if csv_total > 0 else 0
    print(f"\nРазница (API × qty vs CSV): {diff_multiply:+,.2f} руб. ({diff_multiply_percent:+.2f}%)")
    
    diff_raw = api_total_raw - csv_total
    diff_raw_percent = (diff_raw / csv_total * 100) if csv_total > 0 else 0
    print(f"Разница (API raw vs CSV): {diff_raw:+,.2f} руб. ({diff_raw_percent:+.2f}%)")
    
    # Анализ по nm_id
    print("\n" + "=" * 100)
    print("Анализ по nm_id = 200589683:")
    print("=" * 100)
    
    csv_nm = [s for s in csv_sales if s['nm_id'] == '200589683']
    api_nm = [s for s in api_sales if s['nm_id'] == '200589683']
    
    csv_nm_total = sum(s['total'] for s in csv_nm)
    api_nm_total_multiply = sum(s['retail_price_withdisc_rub'] * s['quantity'] for s in api_nm)
    api_nm_total_raw = sum(s['retail_price_withdisc_rub'] for s in api_nm)
    
    print(f"CSV: {len(csv_nm)} записей, сумма = {csv_nm_total:,.2f} руб.")
    print(f"WB API (× qty): {len(api_nm)} записей, сумма = {api_nm_total_multiply:,.2f} руб.")
    print(f"WB API (raw): {len(api_nm)} записей, сумма = {api_nm_total_raw:,.2f} руб.")
    
    # Проверка цен за единицу
    if csv_nm and api_nm:
        print("\nСравнение цен за единицу (первые 5 записей):")
        print(f"{'CSV цена':<15} {'CSV qty':<10} {'CSV total':<15} {'API retail_price':<20} {'API qty':<10} {'API total':<15}")
        print("-" * 100)
        for i in range(min(5, len(csv_nm), len(api_nm))):
            csv_s = csv_nm[i]
            api_s = api_nm[i] if i < len(api_nm) else None
            if api_s:
                api_total = api_s['retail_price_withdisc_rub'] * api_s['quantity']
                print(f"{csv_s['price']:<15.2f} {csv_s['quantity']:<10} {csv_s['total']:<15.2f} {api_s['retail_price_withdisc_rub']:<20.2f} {api_s['quantity']:<10} {api_total:<15.2f}")
            else:
                print(f"{csv_s['price']:<15.2f} {csv_s['quantity']:<10} {csv_s['total']:<15.2f} {'N/A':<20} {'N/A':<10} {'N/A':<15}")
    
    db.close()
    
    # Сохраняем результаты для отчета
    return {
        'csv_total': csv_total,
        'csv_count': len(csv_sales),
        'api_total_multiply': api_total_with_multiply,
        'api_total_raw': api_total_raw,
        'api_count': len(api_sales),
        'diff_multiply': diff_multiply,
        'diff_multiply_percent': diff_multiply_percent,
        'diff_raw': diff_raw,
        'diff_raw_percent': diff_raw_percent,
        'first_api_item': api_sales[0]['raw_item'] if api_sales else None
    }

if __name__ == '__main__':
    results = asyncio.run(main())

