#!/usr/bin/env python3
"""
Тест для проверки существования пользователя в базе данных

Запуск: python testpy/test_database.py
"""

import sys
import os
from pathlib import Path

# Добавляем backend в Python path
backend_path = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_path))

try:
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from dotenv import load_dotenv
    
    # Загружаем переменные окружения
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    print("Установите зависимости: pip install sqlalchemy python-dotenv psycopg2-binary")
    sys.exit(1)

def print_header(text: str):
    """Выводит заголовок теста"""
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}\n")

def print_success(message: str):
    """Выводит сообщение об успехе"""
    print(f"✅ {message}")

def print_error(message: str):
    """Выводит сообщение об ошибке"""
    print(f"❌ {message}")

def test_database_connection():
    """Проверка подключения к базе данных"""
    print_header("Проверка 1: Подключение к базе данных")
    
    database_url = os.getenv(
        "DATABASE_URL",
        f"postgresql://deniszaplakhov@localhost:5432/igdebablo_db"
    )
    
    try:
        engine = create_engine(database_url)
        connection = engine.connect()
        print_success(f"Подключение к базе данных успешно")
        print(f"   URL: {database_url}")
        connection.close()
        return engine
    except Exception as e:
        print_error(f"Не удалось подключиться к базе: {e}")
        print(f"   Проверьте, что PostgreSQL запущен и параметры в .env корректны")
        return None

def test_user_exists(engine, email: str):
    """Проверка существования пользователя"""
    print_header(f"Проверка 2: Пользователь {email}")
    
    try:
        with engine.connect() as conn:
            result = conn.execute(text(
                "SELECT id, email, is_active, is_admin FROM users WHERE email = :email"
            ), {"email": email})
            user = result.fetchone()
            
            if user:
                print_success("Пользователь найден")
                print(f"   ID: {user[0]}")
                print(f"   Email: {user[1]}")
                print(f"   Активен: {user[2]}")
                print(f"   Админ: {user[3]}")
                return True
            else:
                print_error("Пользователь не найден")
                print(f"   Для создания пользователя выполните:")
                print(f"   cd backend && python scripts/create_admin_simple.py --email {email} --password test12345")
                return False
    except Exception as e:
        print_error(f"Ошибка при поиске пользователя: {e}")
        return False

def test_tables_exist(engine):
    """Проверка наличия необходимых таблиц"""
    print_header("Проверка 3: Таблицы в базе данных")
    
    try:
        with engine.connect() as conn:
            result = conn.execute(text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' ORDER BY table_name"
            ))
            tables = [row[0] for row in result.fetchall()]
            
            required_tables = ["users", "wb_accounts", "sales_data"]
            missing_tables = [t for t in required_tables if t not in tables]
            
            if missing_tables:
                print_error(f"Отсутствуют таблицы: {', '.join(missing_tables)}")
                print(f"   Выполните миграции:")
                print(f"   cd backend && alembic upgrade head")
                return False
            else:
                print_success("Все необходимые таблицы существуют")
                print(f"   Найдено таблиц: {len(tables)}")
                return True
    except Exception as e:
        print_error(f"Ошибка при проверке таблиц: {e}")
        return False

def main():
    """Главная функция"""
    print("\n🔍 ТЕСТ БАЗЫ ДАННЫХ")
    
    # Тест 1: Подключение к базе
    engine = test_database_connection()
    if not engine:
        print("\n" + "="*60)
        print("❌ ТЕСТ ПРОВАЛЕН: Нет подключения к базе данных")
        print("="*60 + "\n")
        sys.exit(1)
    
    # Тест 2: Таблицы
    tables_ok = test_tables_exist(engine)
    
    # Тест 3: Пользователь
    user_ok = test_user_exists(engine, "andrey-nch@yandex.ru")
    
    # Итог
    print("\n" + "="*60)
    if user_ok and tables_ok:
        print("✅ ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО")
    else:
        print("⚠️  ЧАСТИЧНЫЙ УСПЕХ: Выполните предложенные команды")
    print("="*60 + "\n")

if __name__ == "__main__":
    main()
