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
from app.services.admin_dashboard_service import AdminDashboardService
from app.utils.auth import get_password_hash


@pytest.fixture()
def db_session(tmp_path):
    database_path = tmp_path / "admin-dashboard-integration.db"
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


def _create_user(
    db_session,
    *,
    email: str,
    is_admin: bool = False,
    is_active: bool = True,
    onboarding_completed: bool = True,
) -> User:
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


def _auth_headers(user: User) -> dict[str, str]:
    token = AuthService.create_token_for_user(user)
    return {"Authorization": f"Bearer {token}"}


def test_admin_dashboard_aggregates_user_and_sync_metrics(client, db_session) -> None:
    admin = _create_user(db_session, email="admin@example.com", is_admin=True, onboarding_completed=True)
    active_user = _create_user(db_session, email="active@example.com", onboarding_completed=True)
    blocked_user = _create_user(
        db_session,
        email="blocked@example.com",
        is_active=False,
        onboarding_completed=False,
    )

    admin_account = WBAccount(user_id=admin.id, api_key="key-1", seller_id="seller-1", is_active=True)
    active_account = WBAccount(user_id=active_user.id, api_key="key-2", seller_id="seller-2", is_active=True)
    inactive_account = WBAccount(user_id=blocked_user.id, api_key="key-3", seller_id="seller-3", is_active=False)
    db_session.add_all([admin_account, active_account, inactive_account])
    db_session.commit()
    db_session.refresh(admin_account)
    db_session.refresh(active_account)
    db_session.refresh(inactive_account)

    now = datetime.now(timezone.utc)
    db_session.add_all(
        [
            SyncTask(user_id=admin.id, wb_account_id=admin_account.id, task_type="sync", status="pending"),
            SyncTask(user_id=active_user.id, wb_account_id=active_account.id, task_type="sync", status="running", started_at=now - timedelta(minutes=15)),
            SyncTask(user_id=blocked_user.id, wb_account_id=inactive_account.id, task_type="sync", status="failed", error_message="boom"),
            SyncTask(user_id=admin.id, wb_account_id=admin_account.id, task_type="sync", status="completed", completed_at=now - timedelta(minutes=30)),
        ]
    )
    db_session.add(
        SalesData(
            user_id=admin.id,
            wb_account_id=admin_account.id,
            nm_id="1001",
            sku="SKU-1",
            sale_dt=now.date(),
            price=100,
            quantity=1,
            commission=10,
            logistics=5,
            operation_type="sale",
        )
    )
    db_session.add(
        OrderData(
            user_id=active_user.id,
            wb_account_id=active_account.id,
            date=now,
            nm_id="1002",
            total_price=200,
            price_with_disc=180,
            finished_price=175,
        )
    )
    db_session.commit()

    response = client.get("/api/admin/dashboard/summary", headers=_auth_headers(admin))

    assert response.status_code == 200
    payload = response.json()
    assert payload["user_metrics"] == {
        "total_users": 3,
        "active_users": 2,
        "blocked_users": 1,
        "admin_users": 1,
        "onboarding_pending_users": 1,
    }
    assert payload["sync_metrics"] == {
        "pending_tasks": 1,
        "running_tasks": 1,
        "failed_tasks": 1,
        "completed_today": 1,
        "connected_wb_users": 2,
    }
    assert payload["data_metrics"]["wb_accounts_total"] == 3
    assert payload["data_metrics"]["wb_accounts_active"] == 2
    assert payload["data_metrics"]["sales_rows_total"] == 1
    assert payload["data_metrics"]["orders_rows_total"] == 1


def test_database_size_fallback_returns_unknown(client, db_session, monkeypatch) -> None:
    admin = _create_user(db_session, email="admin-size@example.com", is_admin=True)

    def _raise_database_size(*args, **kwargs):
        raise RuntimeError("pg_database_size unavailable")

    monkeypatch.setattr(AdminDashboardService, "_get_database_size_bytes", staticmethod(_raise_database_size))

    response = client.get("/api/admin/dashboard/summary", headers=_auth_headers(admin))

    assert response.status_code == 200
    payload = response.json()
    assert payload["data_metrics"]["database_size_bytes"] is None
    assert payload["data_metrics"]["database_size_human"] == "unknown"
    degraded_sections = {item["section"]: item for item in payload["degraded_sections"]}
    assert degraded_sections["database_size"]["status"] == "warning"
