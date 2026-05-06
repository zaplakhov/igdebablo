from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.models.sales_data import SalesData
from app.models.sync_log import SyncLog
from app.models.user import User, UserGroup
from app.models.wb_account import WBAccount
from app.services.auth_service import AuthService
from app.utils.auth import get_password_hash


@pytest.fixture()
def db_session(tmp_path):
    database_path = tmp_path / "wb-classification-audit.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    SalesData.__table__.create(bind=engine, checkfirst=True)
    SyncLog.__table__.create(bind=engine, checkfirst=True)
    session = session_local()
    try:
        yield session
    finally:
        session.close()
        SyncLog.__table__.drop(bind=engine, checkfirst=True)
        SalesData.__table__.drop(bind=engine, checkfirst=True)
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


def _create_user(db_session) -> User:
    user = User(
        email="audit@example.com",
        password_hash=get_password_hash("test-password-123"),
        is_admin=False,
        user_group=UserGroup.FREE,
        is_superadmin=False,
        is_active=True,
        onboarding_completed=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.mark.parametrize("endpoint", ["/api/wb/classification-audit", "/api/v1/wb/classification-audit"])
def test_classification_audit_endpoint_reports_money_quality(client, db_session, endpoint: str) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-audit", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="1001",
                sku="SKU-1",
                sale_dt=date(2026, 4, 25),
                price=1000,
                retail_amount=1000,
                quantity=1,
                commission=250,
                logistics=0,
                for_pay_amount=750,
                operation_type="sale_inferred",
                source_api="finance_v1_sales_reports_detailed",
                is_pnl_included=True,
                needs_classification_review=True,
                classification_reason="sale_like_blank_wb_operation",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="",
                sku="",
                sale_dt=date(2026, 4, 25),
                price=0,
                retail_amount=0,
                quantity=0,
                commission=0,
                logistics=0,
                deduction=120,
                for_pay_amount=0,
                operation_type="unclassified_money_flow",
                source_api="finance_v1_sales_reports_detailed",
                is_pnl_included=False,
                needs_classification_review=True,
                classification_reason="money_without_known_wb_operation",
            ),
        ]
    )
    db_session.add(
        SyncLog(
            wb_account_id=wb_account.id,
            endpoint="finance_reconciliation",
            date_from=date(2026, 4, 1),
            date_to=date(2026, 4, 30),
            status="failed",
            records_fetched=2,
            error_code="reconciliation_failed",
            error_message='{"for_pay_sum": "-5.00"}',
        )
    )
    db_session.commit()

    response = client.get(
        endpoint,
        headers=_auth_headers(user),
        params={
            "date_from": "2026-04-01",
            "date_to": "2026-04-30",
            "wb_account_id": wb_account.id,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_rows"] == 2
    assert payload["sale_inferred_rows"] == 1
    assert payload["unclassified_money_flow_rows"] == 1
    assert payload["other_money_rows"] == 0
    assert payload["money_outside_pnl"] == "120.00"
    assert payload["status"] == "critical"
    assert payload["reconciliation_status"] == "reconciliation_failed"
    assert payload["examples"][0]["operation_type"] == "unclassified_money_flow"
