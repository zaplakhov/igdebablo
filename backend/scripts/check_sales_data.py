#!/usr/bin/env python3
"""
Скрипт для проверки данных о продажах в базе
"""
import sys
import os
from pathlib import Path

# Добавляем путь к приложению
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import SessionLocal
from app.models.sales_data import SalesData


def main():
    """Проверка данных о продажах"""
    db: Session = SessionLocal()
    
    try:
        # Общая статистика
        total_sales = db.query(SalesData).count()
        print(f"📊 Всего продаж в базе: {total_sales}")
        
        if total_sales == 0:
            print("\n⚠️  В базе данных нет данных о продажах.")
            print("   Для синхронизации справочника комиссий необходимо:")
            print("   1. Подключить аккаунт WB через API")
            print("   2. Выполнить синхронизацию продаж")
            return
        
        # Статистика по категориям
        category_stats = db.query(
            SalesData.category,
            func.count(SalesData.id).label('count'),
            func.sum(SalesData.commission).label('total_commission'),
            func.sum(SalesData.price * SalesData.quantity).label('total_price')
        ).filter(
            SalesData.category.isnot(None),
            SalesData.commission > 0,
            SalesData.price > 0
        ).group_by(SalesData.category).all()
        
        print(f"\n📋 Категории с комиссиями ({len(category_stats)} категорий):")
        
        if category_stats:
            for category, count, total_comm, total_price in category_stats:
                avg_rate = (float(total_comm) / float(total_price) * 100) if total_price > 0 else 0
                print(f"  - {category}: {count} продаж, средняя комиссия {avg_rate:.2f}%")
        else:
            print("  ⚠️  Нет категорий с данными о комиссиях")
        
        # Категории с достаточным количеством продаж (>= 10)
        categories_with_enough_sales = [
            (cat, cnt) for cat, cnt, _, _ in category_stats if cnt >= 10
        ]
        
        print(f"\n✅ Категорий с >= 10 продажами: {len(categories_with_enough_sales)}")
        if categories_with_enough_sales:
            print("   Эти категории будут включены в справочник комиссий:")
            for cat, cnt in categories_with_enough_sales:
                print(f"     - {cat}: {cnt} продаж")
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()



