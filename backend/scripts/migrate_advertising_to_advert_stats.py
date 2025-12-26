#!/usr/bin/env python3
"""
Скрипт для миграции существующих данных о рекламе из поля advertising в SalesData
в новую таблицу WBAdvertStats
"""
import sys
sys.path.insert(0, 'backend')

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from decimal import Decimal
from app.config import settings
from app.models.sales_data import SalesData
from app.models.wb_advert_stats import WBAdvertStats

def migrate_advertising_data():
    """Миграция данных о рекламе из SalesData в WBAdvertStats"""
    
    # Создаем сессию БД
    db = sessionmaker(bind=create_engine(settings.DATABASE_URL))()
    
    try:
        print("=" * 80)
        print("Миграция данных о рекламе из SalesData в WBAdvertStats")
        print("=" * 80)
        print()
        
        # Выбираем все записи с advertising > 0
        sales_with_advertising = db.query(SalesData).filter(
            SalesData.advertising > 0
        ).all()
        
        print(f"Найдено записей с advertising > 0: {len(sales_with_advertising)}")
        
        if not sales_with_advertising:
            print("Нет данных для миграции.")
            return
        
        # Группируем по комбинации (user_id, wb_account_id, nm_id, sale_dt)
        # чтобы избежать дублей
        grouped_data = {}
        total_advertising = Decimal(0)
        
        for sale in sales_with_advertising:
            key = (
                sale.user_id,
                sale.wb_account_id,
                sale.nm_id,
                sale.sale_dt
            )
            
            if key not in grouped_data:
                grouped_data[key] = {
                    "user_id": sale.user_id,
                    "wb_account_id": sale.wb_account_id,
                    "nm_id": sale.nm_id,
                    "date": sale.sale_dt,
                    "advertising": Decimal(0),
                }
            
            grouped_data[key]["advertising"] += Decimal(str(sale.advertising or 0))
            total_advertising += Decimal(str(sale.advertising or 0))
        
        print(f"Уникальных комбинаций (user_id, wb_account_id, nm_id, date): {len(grouped_data)}")
        print(f"Общая сумма рекламы: {total_advertising:,.2f} руб.")
        print()
        
        # Создаем записи в WBAdvertStats
        migrated_count = 0
        skipped_count = 0
        
        for key, data in grouped_data.items():
            # Проверяем, не существует ли уже такая запись
            existing = db.query(WBAdvertStats).filter(
                WBAdvertStats.user_id == data["user_id"],
                WBAdvertStats.wb_account_id == data["wb_account_id"],
                WBAdvertStats.advert_id.is_(None),  # NULL для мигрированных данных
                WBAdvertStats.date == data["date"],
                WBAdvertStats.nm_id == str(data["nm_id"])
            ).first()
            
            if existing:
                # Обновляем существующую запись
                existing.spend += data["advertising"]
                skipped_count += 1
            else:
                # Создаем новую запись
                new_record = WBAdvertStats(
                    user_id=data["user_id"],
                    wb_account_id=data["wb_account_id"],
                    advert_id=None,  # Неизвестно из старой системы
                    campaign_name="Мигрировано из SalesData",
                    date=data["date"],
                    nm_id=str(data["nm_id"]),
                    views=0,
                    clicks=0,
                    ctr=None,
                    spend=data["advertising"],
                )
                db.add(new_record)
                migrated_count += 1
        
        # Сохраняем изменения
        db.commit()
        
        print(f"Создано новых записей: {migrated_count}")
        print(f"Обновлено существующих записей: {skipped_count}")
        print(f"Всего обработано: {migrated_count + skipped_count}")
        print()
        
        # Опционально: обнуляем поле advertising в SalesData
        print("Обнуление поля advertising в SalesData...")
        response = input("Обнулить поле advertising в SalesData после миграции? (y/n): ")
        
        if response.lower() == 'y':
            for sale in sales_with_advertising:
                sale.advertising = Decimal(0)
            db.commit()
            print("Поле advertising обнулено в SalesData.")
        else:
            print("Поле advertising оставлено без изменений.")
        
        print()
        print("=" * 80)
        print("Миграция завершена успешно!")
        print("=" * 80)
        
    except Exception as e:
        print(f"Ошибка при миграции: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    migrate_advertising_data()

