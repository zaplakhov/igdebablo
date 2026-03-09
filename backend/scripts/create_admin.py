#!/usr/bin/env python3
"""
Скрипт для создания первого администратора
"""
import sys
import os

# Добавляем корневую папку backend в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.user import User, UserGroup
from app.utils.auth import get_password_hash
from getpass import getpass
from typing import Optional


def create_admin():
    """Создание администратора"""
    db: Session = SessionLocal()
    
    try:
        print("=" * 50)
        print("Создание администратора И где бабло?")
        print("=" * 50)
        
        # Запрашиваем email
        email = input("Введите email администратора: ").strip()
        if not email:
            print("❌ Email не может быть пустым")
            return
        
        # Проверяем, существует ли пользователь
        existing_user = db.query(User).filter(User.email == email).first()
        if existing_user:
            print(f"⚠️  Пользователь с email {email} уже существует")
            make_admin = input("Сделать этого пользователя администратором? (y/n): ").strip().lower()
            if make_admin == 'y':
                existing_user.is_admin = True
                existing_user.user_group = UserGroup.ADMIN
                existing_user.is_superadmin = True
                db.commit()
                print(f"✅ Пользователь {email} теперь администратор")
            elif existing_user.is_admin:
                existing_user.user_group = UserGroup.ADMIN
                existing_user.is_superadmin = True
                db.commit()
                print(f"✅ Администратор {email} синхронизирован с новой моделью ролей")
            else:
                print("Отменено")
            return
        
        # Запрашиваем пароль
        password = getpass("Введите пароль: ")
        if not password:
            print("❌ Пароль не может быть пустым")
            return
        
        password_confirm = getpass("Подтвердите пароль: ")
        if password != password_confirm:
            print("❌ Пароли не совпадают")
            return
        
        # Создаем администратора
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
        
        print("=" * 50)
        print("✅ Администратор успешно создан!")
        print(f"   Email: {admin_user.email}")
        print(f"   ID: {admin_user.id}")
        print(f"   Admin: {admin_user.is_admin}")
        print("=" * 50)
        
    except Exception as e:
        db.rollback()
        print(f"❌ Ошибка при создании администратора: {e}")
        return
    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
