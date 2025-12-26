#!/usr/bin/env python3
"""
Скрипт для применения миграции добавления полей классификации WB
"""
from sqlalchemy import create_engine, text
import os

# Получаем URL базы данных из переменных окружения
db_url = None
env_path = '/Users/deniszaplakhov/projects/igdebablo/backend/.env'
if os.path.exists(env_path):
    with open(env_path, 'r') as f:
        for line in f:
            line = line.strip()
            if line.startswith('DATABASE_URL='):
                db_url = line.split('=', 1)[1].strip()
                break

if not db_url:
    # Дефолтный URL
    db_url = 'postgresql://postgres:postgres@localhost:5432/igdebablo_dev'

print(f"URL базы данных: {db_url}")

try:
    engine = create_engine(db_url)
    
    with engine.connect() as conn:
        print("Подключено к базе данных")
        
        # 1. Добавление новых полей
        print("1. Добавляем новые поля...")
        conn.execute(text("""
            ALTER TABLE sales_data 
                ADD COLUMN IF NOT EXISTS payment_reason VARCHAR(255),
                ADD COLUMN IF NOT EXISTS document_type VARCHAR(255),
                ADD COLUMN IF NOT EXISTS return_quantity INTEGER DEFAULT 0,
                ADD COLUMN IF NOT EXISTS srid VARCHAR(255),
                ADD COLUMN IF NOT EXISTS supply_number VARCHAR(255),
                ADD COLUMN IF NOT EXISTS for_pay_amount NUMERIC(10, 2) DEFAULT 0,
                ADD COLUMN IF NOT EXISTS expense_types VARCHAR(255),
                ADD COLUMN IF NOT EXISTS operation_type VARCHAR(50)
        """))
        print("   ✅ Поля добавлены")
        
        # 2. Создание индексов
        print("2. Создаем индексы...")
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_sales_srid ON sales_data(srid);
            CREATE INDEX IF NOT EXISTS idx_sales_payment_reason ON sales_data(payment_reason);
            CREATE INDEX IF NOT EXISTS idx_sales_operation_type ON sales_data(operation_type)
        """))
        print("   ✅ Индексы созданы")
        
        # 3. Удаление данных за проблемный период
        print("3. Удаляем данные за период 08.12-14 декабря 2025...")
        result = conn.execute(text("""
            DELETE FROM sales_data 
            WHERE sale_dt BETWEEN '2025-12-08' AND '2025-12-14'
        """))
        print(f"   ✅ Удалено {result.rowcount} записей")
        
        conn.commit()
        print("✅ Миграция применена успешно!")
        
except Exception as e:
    print(f"❌ Ошибка при применении миграции: {e}")
