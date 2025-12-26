#!/usr/bin/env python3
"""
Прямая синхронизация данных WB за период через wb_history_sync
"""
import sys
import os
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.wb_account import WBAccount
from app.tasks.wb_history_sync import sync_chunk
from app.services.wb_stats_client import WBStatsClient
from app.utils.encryption import decrypt_token

def main():
    date_from = date(2025, 12, 8)
    date_to = date(2025, 12, 10)
    
    print("=" * 100)
    print(f"Прямая синхронизация данных WB за период {date_from} - {date_to}")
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
    
    wb_account_id = wb_account.id
    user_id = wb_account.user_id
    
    print(f"✅ Найден WB аккаунт ID={wb_account_id}")
    
    # Расшифровываем API ключ
    api_key = decrypt_token(wb_account.api_key)
    
    # Создаем клиент
    client = WBStatsClient(api_key)
    
    # Создаем задачу синхронизации для отслеживания прогресса
    from app.models.sync_task import SyncTask
    sync_task = SyncTask(
        user_id=user_id,
        wb_account_id=wb_account_id,
        task_type='period',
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
        # Синхронизируем данные по частям (chunks)
        # Разбиваем период на дни
        current_date = date_from
        total_imported = 0
        
        while current_date <= date_to:
            chunk_start = current_date
            chunk_end = min(current_date + timedelta(days=0), date_to)  # По одному дню за раз
            
            print(f"  Синхронизация {chunk_start}...")
            
            imported_count = sync_chunk(
                db=db,
                client=client,
                wb_account=wb_account,
                chunk_start=chunk_start,
                chunk_end=chunk_end,
                task_id=sync_task.id
            )
            
            total_imported += imported_count
            print(f"    Загружено: {imported_count} записей")
            
            current_date += timedelta(days=1)
        
        # Обновляем статус задачи
        sync_task.status = 'completed'
        sync_task.records_imported = total_imported
        db.commit()
        print(f"\n✅ Синхронизация завершена! Всего загружено: {total_imported} записей")
        
    except Exception as e:
        print(f"\n❌ Ошибка при синхронизации: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    
    finally:
        db.close()
    
    # Проверяем результаты
    print("\n" + "=" * 100)
    print("Проверка результатов...")
    print("=" * 100)
    
    db_check = SessionLocal()
    try:
        from app.models.sales_data import SalesData
        from sqlalchemy import func
        from decimal import Decimal
        
        sales_count = db_check.query(SalesData).filter(
            SalesData.user_id == user_id,
            SalesData.wb_account_id == wb_account_id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to,
            SalesData.operation_type == 'sale'
        ).count()
        
        total_sales = db_check.query(
            func.sum(SalesData.price * SalesData.quantity)
        ).filter(
            SalesData.user_id == user_id,
            SalesData.wb_account_id == wb_account_id,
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
            percent_api = (diff_api / Decimal('142414.96') * 100) if Decimal('142414.96') > 0 else 0
            percent_csv = (diff_csv / Decimal('139300.34') * 100) if Decimal('139300.34') > 0 else 0
            
            print(f"\nРазница от WB API: {diff_api:+,.2f} руб. ({percent_api:+.2f}%)")
            print(f"Разница от CSV: {diff_csv:+,.2f} руб. ({percent_csv:+.2f}%)")
            
            if abs(percent_api) < 5 and abs(percent_csv) < 5:
                print("\n✅ Отлично! Расхождение в пределах нормы (< 5%)")
            elif abs(percent_api) < 10 and abs(percent_csv) < 10:
                print("\n⚠️  Расхождение умеренное (5-10%)")
            else:
                print("\n❌ Критическое расхождение (> 10%)")
    finally:
        db_check.close()

if __name__ == '__main__':
    main()

