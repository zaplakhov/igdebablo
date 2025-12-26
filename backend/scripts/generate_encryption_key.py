#!/usr/bin/env python3
"""
Скрипт для генерации ключа шифрования
Используйте этот скрипт для генерации безопасного ключа для production
"""
from cryptography.fernet import Fernet
import base64

def generate_key():
    """Генерирует новый ключ шифрования Fernet"""
    key = Fernet.generate_key()
    print("=" * 60)
    print("🔐 Сгенерирован новый ключ шифрования")
    print("=" * 60)
    print()
    print("Добавьте эту строку в ваш .env файл:")
    print()
    print(f"ENCRYPTION_KEY={key.decode('utf-8')}")
    print()
    print("⚠️  ВАЖНО:")
    print("   - Сохраните этот ключ в безопасном месте")
    print("   - НЕ коммитьте его в git")
    print("   - Если ключ потерян, все зашифрованные токены будут недоступны")
    print("=" * 60)

if __name__ == "__main__":
    generate_key()




