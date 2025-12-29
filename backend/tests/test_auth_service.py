"""
Тесты для AuthService
"""
import pytest
from app.services.auth_service import AuthService
from app.schemas.auth import UserRegister
from datetime import datetime, timedelta


def test_register_user(db_session):
    """Тест регистрации нового пользователя"""
    user_data = UserRegister(
        email="test@example.com",
        password="testpassword123",
        nickname="TestUser"
    )
    
    user = AuthService.register_user(db_session, user_data)
    
    assert user is not None
    assert user.email == "test@example.com"
    assert user.nickname == "TestUser"
    assert user.password_hash != "testpassword123"  # Пароль должен быть захеширован


def test_authenticate_user(db_session):
    """Тест аутентификации пользователя"""
    # Сначала регистрируем пользователя
    user_data = UserRegister(
        email="auth@example.com",
        password="authpassword123",
        nickname="AuthUser"
    )
    AuthService.register_user(db_session, user_data)
    
    # Затем проверяем аутентификацию
    user = AuthService.authenticate_user(db_session, "auth@example.com", "authpassword123")
    
    assert user is not None
    assert user.email == "auth@example.com"
    
    # Неверный пароль
    user_wrong = AuthService.authenticate_user(db_session, "auth@example.com", "wrongpassword")
    assert user_wrong is None


def test_create_token_for_user(db_session):
    """Тест создания JWT токена"""
    user_data = UserRegister(
        email="token@example.com",
        password="tokenpassword123",
        nickname="TokenUser"
    )
    user = AuthService.register_user(db_session, user_data)
    
    token = AuthService.create_token_for_user(user)
    
    assert token is not None
    assert isinstance(token, str)
    assert len(token) > 0


def test_get_user_by_id(db_session):
    """Тест получения пользователя по ID"""
    user_data = UserRegister(
        email="id@example.com",
        password="idpassword123",
        nickname="IdUser"
    )
    user = AuthService.register_user(db_session, user_data)
    
    found_user = AuthService.get_user_by_id(db_session, user.id)
    
    assert found_user is not None
    assert found_user.id == user.id
    assert found_user.email == user.email

