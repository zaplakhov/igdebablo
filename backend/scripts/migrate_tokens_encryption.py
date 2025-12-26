#!/usr/bin/env python3
"""
Скрипт для миграции существующих незашифрованных токенов в зашифрованные
Запускать один раз после добавления шифрования
"""
import sys
import os
from pathlib import Path

# Добавляем путь к приложению
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.database import SessionLocal
from app.models.wb_account import WBAccount
from app.utils.encryption import encrypt_token, decrypt_token


def migrate_tokens():
    """Миграция токенов: шифруем незашифрованные токены"""
    db = SessionLocal()
    try:
        accounts = db.query(WBAccount).all()
        migrated_count = 0
        skipped_count = 0
        
        print(f"Найдено аккаунтов: {len(accounts)}")
        
        for account in accounts:
            try:
                # Пробуем расшифровать токен
                # Если это уже зашифрованный токен, decrypt_token вернет его как есть
                # Если это незашифрованный токен, decrypt_token вернет его как есть
                decrypted = decrypt_token(account.api_key)
                
                # Проверяем, зашифрован ли токен
                # Зашифрованные токены обычно длиннее и содержат специфичные символы
                # Простая проверка: если токен не начинается с типичного формата WB токена
                # и выглядит как base64 (зашифрованный), то пропускаем
                is_encrypted = (
                    len(account.api_key) > 100 or  # Зашифрованные токены длиннее
                    account.api_key.startswith('gAAAAA')  # Fernet токены начинаются так
                )
                
                if not is_encrypted:
                    # Шифруем незашифрованный токен
                    encrypted = encrypt_token(account.api_key)
                    account.api_key = encrypted
                    migrated_count += 1
                    print(f"✅ Зашифрован токен для аккаунта ID {account.id}")
                else:
                    skipped_count += 1
                    print(f"⏭️  Пропущен аккаунт ID {account.id} (уже зашифрован)")
                    
            except Exception as e:
                print(f"❌ Ошибка при обработке аккаунта ID {account.id}: {e}")
                continue
        
        db.commit()
        print(f"\n✅ Миграция завершена:")
        print(f"   Зашифровано: {migrated_count}")
        print(f"   Пропущено: {skipped_count}")
        
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
        db.rollback()
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    print("🔐 Начинаем миграцию токенов...")
    migrate_tokens()
    print("✅ Готово!")




