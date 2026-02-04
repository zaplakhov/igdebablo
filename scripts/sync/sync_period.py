#!/usr/bin/env python3
"""
Скрипт для синхронизации данных WB за конкретный период
"""
import sys
import os
import asyncio
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.wb_account import WBAccount
from app.tasks.wb_period_sync import sync_wb_period

def main():
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    print("=" * 100)
    print(f"Синхронизация данных WB за период {date_from} - {date_to}")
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
        print("❌ Не найден активный WB аккаунт для user_id=1")
        db.close()
        return
    
    print(f"✅ Найден WB аккаунт ID={wb_account.id}")
    
    # Создаем задачу синхронизации
    from app.models.sync_task import SyncTask
    sync_task = SyncTask(
        user_id=wb_account.user_id,
        wb_account_id=wb_account.id,
        task_type='period',  # Тип задачи: period для синхронизации за период
        status='in_progress',
        date_from=date_from,
        date_to=date_to
    )
    db.add(sync_task)
    db.commit()
    db.refresh(sync_task)
    
    print(f"✅ Создана задача синхронизации ID={sync_task.id}")
    print(f"\n🔄 Запуск синхронизации...")
    
    try:
        # Запускаем синхронизацию
        sync_wb_period(sync_task.id, wb_account.id, date_from, date_to)
        
        # Обновляем статус задачи
        db.refresh(sync_task)
        print(f"\n✅ Синхронизация завершена!")
        print(f"   Статус: {sync_task.status}")
        print(f"   Загружено записей: {sync_task.records_imported or 0}")
        
        if sync_task.error_message:
            print(f"   ⚠️  Предупреждения: {sync_task.error_message}")
        
    except Exception as e:
        print(f"\n❌ Ошибка при синхронизации: {e}")
        import traceback
        traceback.print_exc()
        
        # Обновляем статус задачи
        sync_task.status = 'failed'
        sync_task.error_message = str(e)
        db.commit()
    
    db.close()
    
    print("\n" + "=" * 100)
    print("Проверка результатов...")
    print("=" * 100)
    
    # Проверяем результаты (создаем новую сессию)
    db_check = SessionLocal()
    try:
        from app.models.sales_data import SalesData
        
        sales_count = db_check.query(SalesData).filter(
            SalesData.user_id == 1,
            SalesData.wb_account_id == wb_account.id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to,
            SalesData.operation_type == 'sale'
        ).count()
        
        from sqlalchemy import func
        from decimal import Decimal
        
        total_sales = db_check.query(
            func.sum(SalesData.price * SalesData.quantity)
        ).filter(
            SalesData.user_id == 1,
            SalesData.wb_account_id == wb_account.id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to,
            SalesData.operation_type == 'sale'
        ).scalar()
        
        print(f"Записей продаж в БД: {sales_count}")
        print(f"Сумма продаж в БД: {Decimal(str(total_sales or 0)):,.2f} руб.")
        print(f"\nОжидаемая сумма из WB API: 142,414.96 руб.")
        print(f"Ожидаемая сумма из CSV: 139,300.34 руб.")
        
        if total_sales:
            diff_api = Decimal(str(total_sales)) - Decimal('142414.96')
            diff_csv = Decimal(str(total_sales)) - Decimal('139300.34')
            print(f"\nРазница от WB API: {diff_api:+,.2f} руб. ({diff_api/Decimal('142414.96')*100:+.2f}%)")
            print(f"Разница от CSV: {diff_csv:+,.2f} руб. ({diff_csv/Decimal('139300.34')*100:+.2f}%)")
    finally:
        db_check.close()

if __name__ == '__main__':
    main()

