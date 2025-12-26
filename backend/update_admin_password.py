#!/usr/bin/env python3
"""
Скрипт для обновления пароля администратора
"""
from sqlalchemy import create_engine, text
import os
import bcrypt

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

        # Обновляем пароль для admin@igdebablo.ru
        result = conn.execute(text("""
            UPDATE users
            SET password_hash = :hash
            WHERE email = 'admin@igdebablo.ru'
        """), {"hash": password_hash})

        conn.commit()

        if result.rowcount > 0:
            print(f"✅ Пароль обновлен для {result.rowcount} пользователя(ей)")
        else:
            print("❌ Пользователь не найден")

        # Проверяем результат
        check = conn.execute(text("""
            SELECT email, is_admin FROM users WHERE email = 'admin@igdebablo.ru'
        """)).fetchone()

        if check:
            print(f"✅ Пользователь найден: email={check[0]}, is_admin={check[1]}")
        else:
            print("❌ Пользователь не найден")

except Exception as e:
    print(f"❌ Ошибка при обновлении пароля: {e}")
