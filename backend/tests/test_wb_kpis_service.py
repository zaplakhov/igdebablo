"""Тесты для WBKPIsService."""
import pytest
from datetime import date, timedelta
from decimal import Decimal
from app.services.wb_kpis_service import WBKPIsService
from app.models.wb_account import WBAccount
from app.models.user import User
from app.utils.auth import get_password_hash


@pytest.fixture
def test_user(db_session):
    """Создание тестового пользователя"""
    user = User(
        email="wb_test@example.com",
        password_hash=get_password_hash("testpassword"),
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_wb_account(db_session, test_user):
    """Создание тестового WB аккаунта"""
    # Используем тестовый токен (будет определен как тестовый)
    account = WBAccount(
        user_id=test_user.id,
        api_key="test_token_here",
        seller_id="test_seller",
        is_active=True
    )
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)
    return account


def test_get_dashboard_kpis_empty(db_session, test_user):
    """Тест получения KPI при отсутствии данных"""
    date_from = date.today() - timedelta(days=30)
    date_to = date.today()
    
    kpis = WBKPIsService.get_dashboard_kpis(
        db_session,
        test_user.id,
        date_from,
        date_to
    )
    
    assert kpis is not None
    assert kpis["sales"] == Decimal(0)
    assert kpis["revenue"] == Decimal(0)
    assert kpis["expenses"] == Decimal(0)


def test_get_dashboard_kpis_caching(db_session, test_user):
    """Тест кэширования KPI"""
    date_from = date.today() - timedelta(days=30)
    date_to = date.today()
    
    # Первый запрос
    kpis1 = WBKPIsService.get_dashboard_kpis(
        db_session,
        test_user.id,
        date_from,
        date_to
    )
    
    # Второй запрос (должен быть из кэша)
    kpis2 = WBKPIsService.get_dashboard_kpis(
        db_session,
        test_user.id,
        date_from,
        date_to
    )
    
    assert kpis1 == kpis2
