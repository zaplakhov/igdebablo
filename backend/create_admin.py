#!/usr/bin/env python3
"""
Скрипт для создания администратора admin@igdebablo.ru
"""
from sqlalchemy import create_engine, text
import os
import bcrypt
from datetime import datetime

# Получаем URL базы данных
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
    db_url = 'postgresql://postgres:postgres@localhost:5432/igdebablo_dev'

print(f"URL базы данных: {db_url}")

# Хэшируем пароль
password = "damin123"
password_bytes = password.encode('utf-8')
salt = bcrypt.gensalt()
password_hash = bcrypt.hashpw(password_bytes, salt).decode('utf-8')

print(f"Пароль: {password}")
print(f"Хэш: {password_hash}")

try:
    engine = create_engine(db_url)

    with engine.connect() as conn:
        print("Подключено к базе данных")

        # Проверяем, существует ли пользователь
        check = conn.execute(text("""
            SELECT id, email, is_admin FROM users WHERE email = 'admin@igdebablo.ru'
        """)).fetchone()

        if check:
            print(f"Пользователь существует: ID={check[0]}, email={check[1]}, is_admin={check[2]}")

            # Обновляем пароль и права
            result = conn.execute(text("""
                UPDATE users
                SET password_hash = :hash,
                    is_admin = true,
                    is_active = true,
                    user_group = 'admin',
                    is_superadmin = true
                WHERE email = 'admin@igdebablo.ru'
            """), {"hash": password_hash})

            conn.commit()
            print(f"✅ Пароль обновлен")
        else:
            print("Пользователь не найден, создаем нового...")

            # Создаем нового администратора
            result = conn.execute(text("""
                INSERT INTO users (email, password_hash, is_admin, is_active, user_group, is_superadmin, created_at)
                VALUES ('admin@igdebablo.ru', :hash, true, true, 'admin', true, :now)
            """), {"hash": password_hash, "now": datetime.now()})

            conn.commit()
            print(f"✅ Пользователь создан")

        # Проверяем результат
        check = conn.execute(text("""
            SELECT id, email, is_admin, is_active, user_group, is_superadmin FROM users WHERE email = 'admin@igdebablo.ru'
        """)).fetchone()

        if check:
            print(f"✅ Пользователь: ID={check[0]}, email={check[1]}, is_admin={check[2]}, is_active={check[3]}, user_group={check[4]}, is_superadmin={check[5]}")
        else:
            print("❌ Пользователь не найден")

except Exception as e:
    print(f"❌ Ошибка: {e}")
    import traceback
    traceback.print_exc()
