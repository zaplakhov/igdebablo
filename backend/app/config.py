"""
Конфигурация приложения
"""
from pydantic import field_validator
from pydantic_settings import BaseSettings
from typing import List
import os
from pathlib import Path


class Settings(BaseSettings):
    """Настройки приложения из переменных окружения"""
    
    # База данных
    DATABASE_URL: str = "postgresql://deniszaplakhov@localhost:5432/igdebablo_db"  # Порт 5432 для локального PostgreSQL
    
    # Redis для Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # JWT
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 часа
    
    # CORS (парсим из строки, разделенной запятыми)
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:9002"
    
    @property
    def cors_origins_list(self) -> List[str]:
        """Возвращает список CORS origins"""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    # Wildberries API
    WB_API_BASE_URL: str = "https://api.wildberries.ru"
    
    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_WEBHOOK_SECRET: str = ""
    TELEGRAM_BOT_USERNAME: str = "igdebablo_bot"  # Имя бота (без @)
    
    # Платежи
    STRIPE_SECRET_KEY: str = ""
    YOOKASSA_SECRET_KEY: str = ""
    
    # Шифрование
    ENCRYPTION_KEY: str = ""  # Ключ для шифрования API токенов (Fernet key в base64)
    
    # Приложение
    DEBUG: bool = True
    PROJECT_NAME: str = "И где бабло? API"
    VERSION: str = "1.0.0"

    @field_validator("JWT_SECRET", "ENCRYPTION_KEY")
    @classmethod
    def strip_secret_values(cls, value: str) -> str:
        return value.strip()

    class Config:
        # Ищем .env файл в нескольких местах:
        # 1. В корне проекта (.env) - приоритет
        # 2. В текущей директории (backend/.env)
        _base_dir = Path(__file__).parent.parent.parent
        _root_env = _base_dir / ".env"
        _backend_env = _base_dir / "backend" / ".env"
        
        # Приоритет: корневой .env, затем backend/.env
        if _root_env.exists():
            env_file = str(_root_env)
        elif _backend_env.exists():
            env_file = str(_backend_env)
        else:
            env_file = ".env"  # Fallback на текущую директорию
        
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"  # Игнорируем дополнительные поля из .env


settings = Settings()

