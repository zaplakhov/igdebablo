#!/usr/bin/env python3
"""
Скрипт для сравнения данных из CSV и базы данных по KPI "Сумма продаж"
"""
import csv
import sys
import os
from datetime import datetime, date
from decimal import Decimal

# Добавляем путь к backend для импорта
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

try:
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from app.config import settings
except ImportError as e:
    print(f"Ошибка импорта: {e}")
    print("Убедитесь, что вы находитесь в корне проекта и зависимости установлены")
    sys.exit(1)

def analyze_csv(csv_file, date_from, date_to):
    """Анализ CSV файла"""
    sales_sum = Decimal(0)
    sales_count = 0
    returns_sum = Decimal(0)
    returns_count = 0
    logistics_sum = Decimal(0)
    logistics_count = 0
    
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
            price_str = row.get('Цена розничная с учетом согласованной скидки', '0')
            quantity_str = row.get('Кол-во', '0')
            
            try:
                price = Decimal(price_str.replace(',', '.'))
                quantity = int(float(quantity_str.replace(',', '.')))
            except:
                continue
            
            if doc_type == 'Продажа' and payment_reason == 'Продажа':
                sales_sum += price * quantity
                sales_count += 1
            elif doc_type == 'Возврат' and payment_reason == 'Возврат':
                returns_sum += price * quantity
                returns_count += 1
            elif payment_reason == 'Логистика':
                logistics_sum += Decimal(row.get('Услуги по доставке товара покупателю', '0').replace(',', '.'))
                logistics_count += 1
    
    return {
        'sales_sum': sales_sum,
        'sales_count': sales_count,
        'returns_sum': returns_sum,
        'returns_count': returns_count,
        'logistics_sum': logistics_sum,
        'logistics_count': logistics_count,
        'revenue': sales_sum - returns_sum
    }

def analyze_db(date_from, date_to, user_id=1):
    """Анализ данных из базы данных"""
    try:
        engine = create_engine(settings.DATABASE_URL)
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        
        # Получаем данные из БД аналогично get_dashboard_kpis
        query = text("""
            SELECT 
                operation_type,
                price,
                quantity,
                commission,
                logistics,
                storage_fee,
                penalty,
                acquiring_fee,
                advertising,
                cashback_commission_change,
                nm_id,
                srid,
                sale_dt
            FROM sales_data
            WHERE user_id = :user_id
            AND sale_dt >= :date_from
            AND sale_dt <= :date_to
            ORDER BY sale_dt, nm_id
        """)
        
        result = db.execute(query, {
            'user_id': user_id,
            'date_from': date_from,
            'date_to': date_to
        })
        
        total_sales = Decimal(0)
        total_returns = Decimal(0)
        sales_count = 0
        returns_count = 0
        
        for row in result:
            op_type = row.operation_type
            sale_price = Decimal(str(row.price or 0))
            quantity = row.quantity
            sale_amount = sale_price * quantity
            
            if op_type == 'sale':
                total_sales += sale_amount
                sales_count += 1
            elif op_type == 'return':
                total_returns += sale_amount
                returns_count += 1
        
        db.close()
        
        return {
            'sales_sum': total_sales,
            'sales_count': sales_count,
            'returns_sum': total_returns,
            'returns_count': returns_count,
            'revenue': total_sales - total_returns
        }
    except Exception as e:
        print(f"Ошибка при работе с БД: {e}")
        import traceback
        traceback.print_exc()
        return None

def main():
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    print("=" * 80)
    print(f"Сравнение данных CSV и БД за период {date_from} - {date_to}")
    print("=" * 80)
    
    # Анализ CSV
    csv_file = 'docs/wb_csv.csv'
    if not os.path.exists(csv_file):
        print(f"Ошибка: файл {csv_file} не найден")
        return
    
    csv_data = analyze_csv(csv_file, date_from, date_to)
    
    print("\n📊 Данные из CSV (личный кабинет WB):")
    print(f"  Продажи: {csv_data['sales_count']} записей, сумма = {csv_data['sales_sum']:,.2f} руб.")
    print(f"  Возвраты: {csv_data['returns_count']} записей, сумма = {csv_data['returns_sum']:,.2f} руб.")
    print(f"  Чистая выручка (продажи - возвраты) = {csv_data['revenue']:,.2f} руб.")
    
    # Анализ БД
    db_data = analyze_db(date_from, date_to)
    
    if db_data:
        print("\n💾 Данные из базы данных:")
        print(f"  Продажи: {db_data['sales_count']} записей, сумма = {db_data['sales_sum']:,.2f} руб.")
        print(f"  Возвраты: {db_data['returns_count']} записей, сумма = {db_data['returns_sum']:,.2f} руб.")
        print(f"  Чистая выручка (продажи - возвраты) = {db_data['revenue']:,.2f} руб.")
        
        # Сравнение
        print("\n📈 Сравнение:")
        sales_diff = db_data['sales_sum'] - csv_data['sales_sum']
        sales_diff_percent = (sales_diff / csv_data['sales_sum'] * 100) if csv_data['sales_sum'] > 0 else 0
        
        print(f"  Разница в сумме продаж: {sales_diff:+,.2f} руб. ({sales_diff_percent:+.2f}%)")
        
        if abs(sales_diff_percent) < 5:
            print("  ✅ Расхождение в пределах нормы (< 5%)")
        elif abs(sales_diff_percent) < 10:
            print("  ⚠️  Расхождение умеренное (5-10%)")
        else:
            print("  ❌ Критическое расхождение (> 10%)")
        
        # Проверка количества записей
        count_diff = db_data['sales_count'] - csv_data['sales_count']
        print(f"  Разница в количестве записей: {count_diff:+d} записей")
        
        if count_diff != 0:
            print(f"    CSV: {csv_data['sales_count']} записей")
            print(f"    БД: {db_data['sales_count']} записей")
    else:
        print("\n❌ Не удалось получить данные из БД")

if __name__ == '__main__':
    main()

