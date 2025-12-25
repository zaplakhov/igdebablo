"""
Утилиты для шифрования чувствительных данных (API токены)
"""
from cryptography.fernet import Fernet
from app.config import settings
import base64
import hashlib
import os


def get_encryption_key() -> bytes:
    """
    Получает ключ шифрования из настроек или генерирует его
    В production должен быть установлен ENCRYPTION_KEY в .env
    """
    encryption_key = getattr(settings, 'ENCRYPTION_KEY', None)
    
    if not encryption_key:
        # Для разработки используем дефолтный ключ (НЕ использовать в production!)
        # В production нужно установить ENCRYPTION_KEY в .env
        default_key = "igdebablo-default-encryption-key-change-in-production-32-chars!!"
        key_bytes = default_key.encode('utf-8')
        # Fernet требует 32 байта в base64
        key_hash = hashlib.sha256(key_bytes).digest()
        return base64.urlsafe_b64encode(key_hash)
    
    # Ключ должен быть в формате Fernet (base64, 32 байта)
    # Если ключ уже в правильном формате, используем его
    try:
        # Проверяем, что это валидный Fernet ключ
        Fernet(encryption_key.encode('utf-8'))
        return encryption_key.encode('utf-8')
    except:
        # Если ключ не в правильном формате, конвертируем его
        key_bytes = encryption_key.encode('utf-8')
        key_hash = hashlib.sha256(key_bytes).digest()
        return base64.urlsafe_b64encode(key_hash)


def encrypt_token(token: str) -> str:
    """
    Шифрует API токен перед сохранением в БД
    
    Args:
        token: Открытый токен
        
    Returns:
        Зашифрованный токен в base64 формате
    """
    if not token:
        return token
    
    key = get_encryption_key()
    fernet = Fernet(key)
    encrypted = fernet.encrypt(token.encode('utf-8'))
    return encrypted.decode('utf-8')


def decrypt_token(encrypted_token: str) -> str:
    """
    Расшифровывает API токен из БД
    
    Args:
        encrypted_token: Зашифрованный токен из БД
        
    Returns:
        Расшифрованный токен
    """
    if not encrypted_token:
        return encrypted_token
    
    try:
        key = get_encryption_key()
        fernet = Fernet(key)
        decrypted = fernet.decrypt(encrypted_token.encode('utf-8'))
        return decrypted.decode('utf-8')
    except Exception as e:
        # Если не удалось расшифровать, возможно это старый незашифрованный токен
        # В этом случае возвращаем как есть (для обратной совместимости)
        # В production это должно логироваться как ошибка
        return encrypted_token

