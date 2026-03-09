#!/usr/bin/env python3
"""
Простой скрипт для создания администратора с дефолтными данными

Использование:
1. С виртуальным окружением:
   cd backend
   source venv/bin/activate  # или venv\Scripts\activate на Windows
   python scripts/create_admin_simple.py

2. Через Docker:
   docker-compose exec backend python scripts/create_admin_simple.py
"""
import sys
import os

# Добавляем корневую папку backend в путь
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.user import User, UserGroup
from app.utils.auth import get_password_hash


def create_default_admin():
    """Создание администратора с дефолтными данными"""
    db: Session = SessionLocal()
    
    email = "admin@igdebablo.ru"
    password = "admin123"  # ⚠️ ИЗМЕНИТЕ ПАРОЛЬ В PRODUCTION!
    
    try:
        # Проверяем, существует ли уже админ
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            if existing.is_admin:
                existing.user_group = UserGroup.ADMIN
                existing.is_superadmin = True
                db.commit()
                print(f"✅ Администратор {email} уже существует")
                print(f"   Пароль: {password}")
            else:
                existing.is_admin = True
                existing.user_group = UserGroup.ADMIN
                existing.is_superadmin = True
                db.commit()
                print(f"✅ Пользователь {email} теперь администратор")
                print(f"   Пароль: {password}")
            return
        
        # Создаем нового администратора
        # Используем ту же функцию хеширования, что и в auth_service
        hashed_password = get_password_hash(password)
        admin_user = User(
            email=email,
            password_hash=hashed_password,
            is_active=True,
            is_admin=True,
            user_group=UserGroup.ADMIN,
            is_superadmin=True,
        )
        
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)
        
        print("=" * 60)
        print("✅ Администратор создан!")
        print("=" * 60)
        print(f"Email:    {email}")
        print(f"Password: {password}")
        print("=" * 60)
        print("⚠️  ВАЖНО: Измените пароль после первого входа!")
        print("=" * 60)
        
    except Exception as e:
        db.rollback()
        print(f"❌ Ошибка: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    create_default_admin()
