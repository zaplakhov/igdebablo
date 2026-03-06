# === TEST BOOTSTRAP START ===
# Устанавливаем тестовые env vars ДО любого импорта из app.*
import os

# Обязательные тестовые значения для обязательных production secret-ов
os.environ.setdefault("JWT_SECRET", "test-secret-for-ci-only-do-not-use-in-production")
os.environ.setdefault("ENCRYPTION_KEY", "test-encryption-key-32-bytes-long==")
# === TEST BOOTSTRAP END ===

"""
Конфигурация pytest для тестов
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from app.database import Base, get_db
from app.main import app
from app.config import settings

# Используем тестовую БД
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "postgresql://deniszaplakhov@localhost:5432/igdebablo_test")

# Создаем тестовый движок БД
test_engine = create_engine(TEST_DATABASE_URL)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db_session():
    """Создание тестовой сессии БД"""
    Base.metadata.create_all(bind=test_engine)
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session):
    """Создание тестового клиента FastAPI"""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

