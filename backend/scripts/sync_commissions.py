#!/usr/bin/env python3
"""
Скрипт для синхронизации справочника комиссий из исторических данных продаж
"""
import sys
import os
from pathlib import Path

# Добавляем путь к приложению
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.services.commission_service import CommissionService


def main():
    """Синхронизация справочника комиссий"""
    db: Session = SessionLocal()
    
    try:
        print("🔄 Начинаю синхронизацию справочника комиссий...")
        
        # Минимальное количество продаж для категории
        min_sales_count = 10
        
        updated_count = CommissionService.sync_commissions_from_sales(
            db, min_sales_count=min_sales_count
        )
        
        print(f"✅ Синхронизация завершена!")
        print(f"📊 Обновлено/создано записей: {updated_count}")
        
        # Показываем список созданных комиссий
        if updated_count > 0:
            commissions = CommissionService.get_all_commissions(db, active_only=True)
            print(f"\n📋 Справочник комиссий ({len(commissions)} записей):")
            for comm in commissions:
                print(f"  - {comm.category_name}: {comm.commission_rate}%")
        else:
            print("\n⚠️  Не найдено категорий с достаточным количеством продаж для создания справочника")
            print(f"   (минимум {min_sales_count} продаж на категорию)")
            
    except Exception as e:
        print(f"❌ Ошибка при синхронизации: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()



