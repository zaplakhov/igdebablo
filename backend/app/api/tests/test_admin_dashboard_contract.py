from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models.order_data import OrderData
from app.models.sales_data import SalesData
from app.models.sync_task import SyncTask
from app.models.user import User, UserGroup
from app.models.wb_account import WBAccount
from app.services.auth_service import AuthService
from app.utils.auth import get_password_hash


@pytest.fixture()
def db_session(tmp_path):
    database_path = tmp_path / "admin-dashboard-contract.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    SyncTask.__table__.create(bind=engine, checkfirst=True)
    SalesData.__table__.create(bind=engine, checkfirst=True)
    OrderData.__table__.create(bind=engine, checkfirst=True)
    session = session_local()
    try:
        yield session
    finally:
        session.close()
        OrderData.__table__.drop(bind=engine, checkfirst=True)
        SalesData.__table__.drop(bind=engine, checkfirst=True)
        SyncTask.__table__.drop(bind=engine, checkfirst=True)
        WBAccount.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _auth_headers(user: User) -> dict[str, str]:
    token = AuthService.create_token_for_user(user)
    return {"Authorization": f"Bearer {token}"}


def _create_user(db_session, *, email: str, is_admin: bool, is_active: bool = True, onboarding_completed: bool = True) -> User:
    user = User(
        email=email,
        password_hash=get_password_hash("test-password-123"),
        is_admin=is_admin,
        user_group=UserGroup.ADMIN if is_admin else UserGroup.FREE,
        is_superadmin=is_admin,
        is_active=is_active,
        onboarding_completed=onboarding_completed,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def test_admin_dashboard_requires_authentication(client) -> None:
    response = client.get("/api/admin/dashboard/summary")

    assert response.status_code == 401


def test_admin_dashboard_requires_admin_role(client, db_session) -> None:
    user = _create_user(db_session, email="user@example.com", is_admin=False)

    response = client.get("/api/admin/dashboard/summary", headers=_auth_headers(user))

    assert response.status_code == 403


def test_admin_dashboard_contract_returns_expected_sections(client, db_session) -> None:
    admin = _create_user(db_session, email="admin@example.com", is_admin=True)
    wb_account = WBAccount(user_id=admin.id, api_key="secret", seller_id="seller-1", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add(
        SyncTask(
            user_id=admin.id,
            wb_account_id=wb_account.id,
            task_type="sync",
            status="running",
            started_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
    )
    db_session.commit()

    response = client.get("/api/admin/dashboard/summary", headers=_auth_headers(admin))

    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {
        "generated_at",
        "overall_status",
        "summary",
        "health",
        "user_metrics",
        "data_metrics",
        "sync_metrics",
        "feature_flags",
        "degraded_sections",
    }
    assert set(payload["health"].keys()) == {"api", "database", "cache"}
    assert set(payload["summary"].keys()) == {
        "critical_count",
        "warning_count",
        "degraded_sections_count",
        "admin_users_count",
    }
    assert payload["user_metrics"]["admin_users"] == 1
    assert payload["sync_metrics"]["running_tasks"] == 1


def test_admin_dashboard_degraded_sections_on_secondary_failures(client, db_session, monkeypatch) -> None:
    admin = _create_user(db_session, email="admin-degraded@example.com", is_admin=True)

    monkeypatch.setattr(
        "app.services.admin_dashboard_service.get_cache_stats",
        lambda: (_ for _ in ()).throw(RuntimeError("cache unavailable")),
    )

    monkeypatch.setattr(
        "app.services.admin_dashboard_service.get_rollout_percentage",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("feature flags unavailable")),
    )

    response = client.get("/api/admin/dashboard/summary", headers=_auth_headers(admin))

    assert response.status_code == 200
    payload = response.json()
    degraded_sections = {item["section"]: item for item in payload["degraded_sections"]}
    assert degraded_sections["cache"]["status"] == "warning"
    assert degraded_sections["feature_flags"]["status"] == "warning"
    assert payload["feature_flags"]["status"] == "unknown"
