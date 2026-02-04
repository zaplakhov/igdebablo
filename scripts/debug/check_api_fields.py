#!/usr/bin/env python3
"""
Проверка полей из API для понимания проблемы фильтрации
"""
import sys
import os
from datetime import date
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.wb_account import WBAccount
from app.services.wb_stats_client import WBStatsClient
from app.utils.encryption import decrypt_token

def main():
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    print("=" * 100)
    print(f"Проверка полей из API за период {date_from} - {date_to}")
    print("=" * 100)
    
    # Подключаемся к БД
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    # Получаем WB аккаунт
    wb_account = db.query(WBAccount).filter(
        WBAccount.user_id == 1,
        WBAccount.is_active == True
    ).first()
    
    if not wb_account:
        print("❌ Не найден активный WB аккаунт")
        db.close()
        return
    
    # Расшифровываем API ключ
    api_key = decrypt_token(wb_account.api_key)
    
    # Создаем клиент
    client = WBStatsClient(api_key)
    
    try:
        # Получаем данные за один день для анализа
        sales_data = client.get_sales_report(
            date_from=date_from.isoformat(),
            date_to=date_from.isoformat(),  # Только один день
            limit=100000,
            rrdid=0
        )
        
        print(f"\n✅ Получено {len(sales_data)} записей из API за {date_from}")
        
        if not sales_data:
            print("❌ Нет данных от API")
            return
        
        # Анализируем поля
        doc_types = Counter()
        oper_names = Counter()
        all_keys = set()
        
        for item in sales_data:
            # Собираем все ключи
            all_keys.update(item.keys())
            
            # Анализируем doc_type_name
            doc_type = item.get("doc_type_name") or item.get("docTypeName") or item.get("document_type") or ""
            if doc_type:
                doc_types[doc_type] += 1
            
            # Анализируем supplier_oper_name
            oper_name = item.get("supplier_oper_name") or item.get("supplierOperName") or item.get("payment_reason") or ""
            if oper_name:
                oper_names[oper_name] += 1
        
        print(f"\nВсего уникальных ключей в ответе: {len(all_keys)}")
        print(f"\nУникальные doc_type_name (первые 20):")
        for doc_type, count in doc_types.most_common(20):
            print(f"  '{doc_type}': {count}")
        
        print(f"\nУникальные supplier_oper_name (первые 20):")
        for oper_name, count in oper_names.most_common(20):
            print(f"  '{oper_name}': {count}")
        
        # Проверяем записи с doc_type_name="Продажа" и supplier_oper_name="Продажа"
        sales_count = 0
        for item in sales_data:
            doc_type = item.get("doc_type_name", "") or item.get("docTypeName", "")
            oper_name = item.get("supplier_oper_name", "") or item.get("supplierOperName", "")
            if doc_type == "Продажа" and oper_name == "Продажа":
                sales_count += 1
        
        print(f"\nЗаписей с doc_type_name='Продажа' И supplier_oper_name='Продажа': {sales_count}")
        
        # Показываем пример первой записи продажи
        for item in sales_data:
            doc_type = item.get("doc_type_name", "") or item.get("docTypeName", "")
            oper_name = item.get("supplier_oper_name", "") or item.get("supplierOperName", "")
            if doc_type == "Продажа" and oper_name == "Продажа":
                print(f"\nПример записи продажи:")
                print(f"  doc_type_name: {item.get('doc_type_name')}")
                print(f"  docTypeName: {item.get('docTypeName')}")
                print(f"  supplier_oper_name: {item.get('supplier_oper_name')}")
                print(f"  supplierOperName: {item.get('supplierOperName')}")
                print(f"  retail_price_withdisc_rub: {item.get('retail_price_withdisc_rub')}")
                print(f"  retailPriceWithdiscRub: {item.get('retailPriceWithdiscRub')}")
                print(f"  quantity: {item.get('quantity')}")
                break
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
    finally:
        client.close()
        db.close()

if __name__ == '__main__':
    main()

