"""
Настройка подключения к базе данных
"""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.utils.security import validate_security_settings


# Проверяем security настройки перед созданием engine
validate_security_settings(
    {
        "DEBUG": settings.DEBUG,
        "JWT_SECRET": settings.JWT_SECRET,
        "ENCRYPTION_KEY": settings.ENCRYPTION_KEY,
    }
)

# Создание движка базы данных
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,  # Проверка соединения перед использованием
    pool_size=10,
    max_overflow=20,
)

# Создание фабрики сессий
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Базовый класс для моделей
Base = declarative_base()


def get_db():
    """
    Dependency для получения сессии БД
    Используется в FastAPI роутах
    """
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        # Откатываем транзакцию при ошибке
        db.rollback()
        raise
    finally:
        db.close()

