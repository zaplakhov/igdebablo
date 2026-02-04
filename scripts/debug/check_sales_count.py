#!/usr/bin/env python3
"""
Проверка количества продаж за период
"""
import sys
import os
from datetime import date, timedelta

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
    
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    
    wb_account = db.query(WBAccount).filter(
        WBAccount.user_id == 1,
        WBAccount.is_active == True
    ).first()
    
    api_key = decrypt_token(wb_account.api_key)
    client = WBStatsClient(api_key)
    
    total_sales = 0
    current_date = date_from
    
    print("=" * 100)
    print(f"Проверка количества продаж за период {date_from} - {date_to}")
    print("=" * 100)
    
    while current_date <= date_to:
        sales_data = client.get_sales_report(
            date_from=current_date.isoformat(),
            date_to=current_date.isoformat(),
            limit=100000,
            rrdid=0
        )
        
        sales_count = 0
        for item in sales_data:
            doc_type = item.get('doc_type_name', '') or item.get('docTypeName', '')
            oper_name = item.get('supplier_oper_name', '') or item.get('supplierOperName', '')
            if doc_type == 'Продажа' and oper_name == 'Продажа':
                sales_count += 1
        
        print(f'{current_date}: {len(sales_data)} записей всего, {sales_count} продаж')
        total_sales += sales_count
        current_date += timedelta(days=1)
    
    print(f'\nВсего продаж за период: {total_sales}')
    
    client.close()
    db.close()

if __name__ == '__main__':
    main()

