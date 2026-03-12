from datetime import date
from typing import Any, cast

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.models.notification import Notification, NotificationLog
from app.models.sales_data import SalesData
from app.models.user import User, UserGroup
from app.models.wb_account import WBAccount
from app.services.notification_service import NOTIFICATION_RUNTIME_UNAVAILABLE_DETAIL, NotificationService
from app.services.auth_service import AuthService
from app.utils.auth import get_password_hash


def _create_user(session, email: str = "notify@example.com") -> User:
    user = User(email=email, password_hash=get_password_hash("test-password-123"), is_active=True, user_group=UserGroup.FREE, onboarding_completed=True)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {AuthService.create_token_for_user(user)}"}


def _seed_sales(session, user: User) -> None:
    account = WBAccount(user_id=user.id, api_key="key", seller_id="seller", is_active=True)
    session.add(account)
    session.commit()
    session.refresh(account)
    for idx in range(3):
        session.add(SalesData(user_id=user.id, wb_account_id=account.id, nm_id=f"100{idx}", sku="BAD-SKU", sale_dt=date.today(), price=100, quantity=1, commission=20, logistics=15, advertising=80, cost_price=120, profit=-60, roi=-25, operation_type="sale"))
    session.commit()


def test_settings_contract_uses_canonical_user_telegram_and_patch_has_no_chat_id(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'notifications-contract.db'}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    Notification.__table__.create(bind=engine, checkfirst=True)
    NotificationLog.__table__.create(bind=engine, checkfirst=True)
    session = session_local()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        user = _create_user(session)
        cast(Any, user).telegram_id = "123456"
        session.commit()
        with TestClient(app) as client:
            response = client.get("/api/notifications/settings", headers=_auth_headers(user))
            patched = client.patch("/api/notifications/settings", headers=_auth_headers(user), json={"preset": "working_day", "rules": {"sku_bleeding": {"delivery_mode": "business_hours"}}})
        assert response.status_code == 200
        assert "telegram_chat_id" not in response.json()
        assert response.json()["channel"]["telegram_target"] == "123456"
        assert response.json()["digest"]["slots"] == [response.json()["digest"]["time"]]
        profit_rule = next(rule for rule in response.json()["rules"] if rule["rule_code"] == "profit_drop")
        assert profit_rule["threshold_mode"] == "baseline_relative"
        assert patched.status_code == 200
        assert patched.json()["preset"] == "working_day"
    finally:
        app.dependency_overrides.clear()
        session.close()


def test_history_unread_mark_read_and_clear_contract(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'notifications-history.db'}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    Notification.__table__.create(bind=engine, checkfirst=True)
    NotificationLog.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    SalesData.__table__.create(bind=engine, checkfirst=True)
    session = session_local()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        user = _create_user(session, email="history@example.com")
        _seed_sales(session, user)
        with TestClient(app) as client:
            checked = client.post("/api/notifications/check", headers=_auth_headers(user))
            unread = client.get("/api/notifications/unread", headers=_auth_headers(user))
            history = client.get("/api/notifications/history", headers=_auth_headers(user))
            marked = client.post("/api/notifications/mark-read", headers=_auth_headers(user), json={"all": True})
            cleared = client.post("/api/notifications/clear", headers=_auth_headers(user), json={"all": True})
            history_after = client.get("/api/notifications/history", headers=_auth_headers(user))
        assert checked.status_code == 200
        assert checked.json()["alerts_sent"] >= 1
        assert unread.json()["unread_total"] >= 1
        assert len(history.json()) >= 1
        assert history.json()[0]["triggered_at"]
        assert marked.json()["affected"] >= 1
        assert cleared.json()["affected"] >= 1
        assert history_after.json() == []
    finally:
        app.dependency_overrides.clear()
        session.close()


@pytest.mark.parametrize(
    ("endpoint", "service_method", "create_notifications"),
    [
        ("/api/notifications/settings", "get_settings_snapshot", False),
        ("/api/notifications/unread", "get_unread_summary", True),
        ("/api/notifications/history", "get_history", True),
    ],
)
def test_read_endpoints_return_diagnostic_503_when_notification_runtime_is_unavailable(tmp_path, monkeypatch, endpoint: str, service_method: str, create_notifications: bool) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'notifications-runtime-drift.db'}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    if create_notifications:
        Notification.__table__.create(bind=engine, checkfirst=True)
        NotificationLog.__table__.create(bind=engine, checkfirst=True)
    session = session_local()

    def override_get_db():
        yield session

    def raise_runtime_drift(*args, **kwargs):
        raise OperationalError("SELECT notifications", {}, Exception("no such column: notifications.rules_json"))

    monkeypatch.setattr(NotificationService, service_method, raise_runtime_drift)
    app.dependency_overrides[get_db] = override_get_db

    try:
        user = _create_user(session, email=f"runtime-{service_method}@example.com")
        with TestClient(app) as client:
            response = client.get(endpoint, headers=_auth_headers(user))

        assert response.status_code == 503
        assert response.json() == {"detail": NOTIFICATION_RUNTIME_UNAVAILABLE_DETAIL}
    finally:
        app.dependency_overrides.clear()
        session.close()
