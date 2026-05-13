from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.models.kpi_thresholds import KPIThresholds
from app.models.sales_data import SalesData
from app.models.user import User, UserGroup
from app.models.wb_account import WBAccount
from app.models.wb_advert_stats import WBAdvertStats
from app.services.auth_service import AuthService
from app.services.dashboard_sales_dynamics_service import DashboardSalesDynamicsService
from app.utils.auth import get_password_hash


@pytest.fixture()
def db_session(tmp_path):
    database_path = tmp_path / "dashboard-v2-contract.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    SalesData.__table__.create(bind=engine, checkfirst=True)
    WBAdvertStats.__table__.create(bind=engine, checkfirst=True)
    KPIThresholds.__table__.create(bind=engine, checkfirst=True)
    session = session_local()
    try:
        yield session
    finally:
        session.close()
        KPIThresholds.__table__.drop(bind=engine, checkfirst=True)
        WBAdvertStats.__table__.drop(bind=engine, checkfirst=True)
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
        email="dashboard@example.com",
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


def test_dashboard_kpi_summary_requires_authentication(client) -> None:
    response = client.post(
        "/api/v1/dashboard/kpi-summary",
        json={"period": {"from": "2026-03-01", "to": "2026-03-30"}, "compare": "previous_period"},
    )

    assert response.status_code == 401


def test_dashboard_kpi_summary_returns_expected_contract(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-1", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            KPIThresholds(user_id=user.id),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="1001",
                sku="SKU-1001",
                sale_dt=date(2026, 3, 10),
                price=1000,
                quantity=1,
                commission=100,
                logistics=80,
                storage_fee=20,
                penalty=0,
                acquiring_fee=10,
                advertising=0,
                cashback_commission_change=0,
                cost_price=500,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="1001",
                sku="SKU-1001",
                sale_dt=date(2026, 2, 10),
                price=800,
                quantity=1,
                commission=90,
                logistics=70,
                storage_fee=15,
                penalty=0,
                acquiring_fee=8,
                advertising=0,
                cashback_commission_change=0,
                cost_price=400,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            WBAdvertStats(
                user_id=user.id,
                wb_account_id=wb_account.id,
                advert_id=1,
                campaign_name="Campaign",
                date=date(2026, 3, 10),
                nm_id=1001,
                spend=60,
            ),
            WBAdvertStats(
                user_id=user.id,
                wb_account_id=wb_account.id,
                advert_id=2,
                campaign_name="Campaign prev",
                date=date(2026, 2, 10),
                nm_id=1001,
                spend=40,
            ),
        ]
    )
    db_session.commit()

    response = client.post(
        "/api/v1/dashboard/kpi-summary",
        headers=_auth_headers(user),
        json={
            "account_id": wb_account.id,
            "period": {"from": "2026-03-01", "to": "2026-03-30"},
            "compare": "previous_period",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {
        "currency",
        "period",
        "previous_period",
        "hero_summary",
        "what_changed",
        "priority_actions",
        "cards",
        "segmentation",
        "classification_audit",
        "ssot_version",
    }
    assert payload["hero_summary"]["gross_profit"] == "230.00"
    assert payload["hero_summary"]["status"] in {"ok", "warn", "critical"}
    assert len(payload["cards"]) == 6
    assert {card["key"] for card in payload["cards"]} == {
        "gross_profit",
        "margin_pct",
        "roi_pct",
        "drr_pct",
        "logistics_pct",
        "returns_pct",
    }
    assert set(payload["what_changed"].keys()) == {"improved", "worsened"}
    assert payload["classification_audit"]["status"] in {"ok", "warn", "critical"}
    assert payload["classification_audit"]["total_rows"] == 1


def test_dashboard_overview_returns_combined_payload_with_limited_queries(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-overview", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            KPIThresholds(user_id=user.id),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="8801",
                sku="SKU-8801",
                sale_dt=date(2026, 4, 10),
                price=1500,
                quantity=1,
                commission=150,
                logistics=90,
                storage_fee=15,
                penalty=0,
                acquiring_fee=12,
                advertising=0,
                cashback_commission_change=0,
                cost_price=1100,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="8801",
                sku="SKU-8801",
                sale_dt=date(2026, 4, 3),
                price=1200,
                quantity=1,
                commission=130,
                logistics=80,
                storage_fee=10,
                penalty=0,
                acquiring_fee=10,
                advertising=0,
                cashback_commission_change=0,
                cost_price=600,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            WBAdvertStats(
                user_id=user.id,
                wb_account_id=wb_account.id,
                advert_id=8801,
                campaign_name="Campaign overview",
                date=date(2026, 4, 10),
                nm_id=8801,
                spend=90,
            ),
            WBAdvertStats(
                user_id=user.id,
                wb_account_id=wb_account.id,
                advert_id=8802,
                campaign_name="Campaign overview prev",
                date=date(2026, 4, 3),
                nm_id=8801,
                spend=40,
            ),
        ]
    )
    db_session.commit()

    select_statements: list[str] = []

    def capture_select(_conn, _cursor, statement, _parameters, _context, _executemany) -> None:
        if statement.lstrip().lower().startswith("select"):
            select_statements.append(statement)

    event.listen(db_session.bind, "before_cursor_execute", capture_select)
    try:
        response = client.post(
            "/api/v1/dashboard/overview",
            headers=_auth_headers(user),
            json={
                "account_id": wb_account.id,
                "period": {"from": "2026-04-10", "to": "2026-04-16"},
                "compare": "previous_period",
                "sales_bucket": "day",
                "ads_bucket": "week",
                "top_leaks": {
                    "dimension": "sku",
                    "limit": 5,
                    "offset": 0,
                    "sort": {"field": "gross_profit", "direction": "asc"},
                },
            },
        )
    finally:
        event.remove(db_session.bind, "before_cursor_execute", capture_select)

    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {
        "summary",
        "waterfall",
        "expense_structure",
        "top_leaks",
        "ads_mini_pnl",
        "sales_dynamics",
    }
    assert payload["summary"]["hero_summary"]["gross_profit"] == "43.00"
    assert payload["waterfall"]["balance_check"]["is_balanced"] is True
    assert payload["expense_structure"]["totals"]["matches_kpi_expenses"] is True
    assert payload["top_leaks"]["items"][0]["id"] == "SKU-8801"
    assert payload["ads_mini_pnl"]["totals"]["ad_spend"] == "90.00"
    assert len(payload["sales_dynamics"]["series"]) == 7
    first_action = payload["summary"]["priority_actions"][0]
    assert first_action["source_key"] == "margin_pct"
    assert first_action["confidence"] in {"high", "medium"}
    assert len(first_action["evidence"]) >= 3
    assert len(first_action["steps"]) >= 2
    assert "SKU-8801" in " ".join(
        [first_action["title"], first_action["description"], first_action["impact"] or ""]
        + [fact["value"] for fact in first_action["evidence"]]
        + first_action["steps"]
    )
    assert "Оцените динамику метрики" not in first_action["description"]
    assert len(select_statements) <= 14


def test_dashboard_kpi_summary_prefers_finance_rows_over_legacy_duplicates(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-finance", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            KPIThresholds(user_id=user.id),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="1001",
                sku="SKU-1001",
                sale_dt=date(2026, 3, 10),
                price=9000,
                quantity=1,
                commission=0,
                logistics=0,
                storage_fee=0,
                penalty=0,
                acquiring_fee=0,
                advertising=0,
                cashback_commission_change=0,
                cost_price=0,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
                source_api="legacy_report_detail_by_period",
                wb_rrd_id="legacy-1001",
                is_pnl_included=True,
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="1001",
                sku="SKU-1001",
                sale_dt=date(2026, 3, 10),
                price=1000,
                quantity=1,
                commission=100,
                logistics=50,
                storage_fee=0,
                penalty=0,
                acquiring_fee=0,
                advertising=0,
                cashback_commission_change=0,
                cost_price=500,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
                source_api="finance_v1_sales_reports_detailed",
                wb_rrd_id="finance-1001",
                is_pnl_included=True,
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="1002",
                sku="SKU-1002",
                sale_dt=date(2026, 3, 11),
                price=400,
                quantity=1,
                commission=40,
                logistics=10,
                storage_fee=0,
                penalty=0,
                acquiring_fee=0,
                advertising=0,
                cashback_commission_change=0,
                cost_price=100,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
                source_api="legacy_report_detail_by_period",
                wb_rrd_id="legacy-1002",
                is_pnl_included=True,
            ),
        ]
    )
    db_session.commit()

    response = client.post(
        "/api/v1/dashboard/kpi-summary",
        headers=_auth_headers(user),
        json={"period": {"from": "2026-03-10", "to": "2026-03-11"}, "compare": "previous_period"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["hero_summary"]["gross_profit"] == "600.00"
    assert payload["cards"][0]["current"] == "600.00"


def test_dashboard_profit_waterfall_returns_balanced_response(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-2", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="2002",
                sku="SKU-2002",
                sale_dt=date(2026, 3, 11),
                price=1200,
                quantity=1,
                commission=120,
                logistics=90,
                storage_fee=20,
                penalty=0,
                acquiring_fee=10,
                advertising=0,
                cashback_commission_change=0,
                cost_price=600,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="2002",
                sku="SKU-2002",
                sale_dt=date(2026, 2, 11),
                price=1000,
                quantity=1,
                commission=100,
                logistics=80,
                storage_fee=15,
                penalty=0,
                acquiring_fee=8,
                advertising=0,
                cashback_commission_change=0,
                cost_price=550,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
        ]
    )
    db_session.commit()

    response = client.post(
        "/api/v1/dashboard/profit-waterfall",
        headers=_auth_headers(user),
        json={
            "account_id": wb_account.id,
            "period": {"from": "2026-03-01", "to": "2026-03-30"},
            "compare": "previous_period",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {"delta_profit_total", "factors", "balance_check"}
    assert len(payload["factors"]) == 9
    assert payload["balance_check"]["is_balanced"] is True


def test_dashboard_expense_structure_returns_totals_and_rows(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-3", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            KPIThresholds(user_id=user.id),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="3003",
                sku="SKU-3003",
                sale_dt=date(2026, 3, 12),
                price=1500,
                quantity=1,
                commission=150,
                logistics=120,
                storage_fee=25,
                penalty=5,
                acquiring_fee=15,
                advertising=0,
                cashback_commission_change=0,
                cost_price=700,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            WBAdvertStats(
                user_id=user.id,
                wb_account_id=wb_account.id,
                advert_id=33,
                campaign_name="Campaign structure",
                date=date(2026, 3, 12),
                nm_id=3003,
                spend=70,
            ),
        ]
    )
    db_session.commit()

    response = client.post(
        "/api/v1/dashboard/expense-structure",
        headers=_auth_headers(user),
        json={
            "account_id": wb_account.id,
            "period": {"from": "2026-03-01", "to": "2026-03-30"},
            "compare": "previous_period",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {"currency", "totals", "rows"}
    assert payload["currency"] == "RUB"
    assert len(payload["rows"]) == 7
    assert payload["totals"]["matches_kpi_expenses"] is True


def test_dashboard_top_leaks_returns_items(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-4", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            KPIThresholds(user_id=user.id),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="4004",
                sku="SKU-4004",
                sale_dt=date(2026, 3, 12),
                price=1000,
                quantity=1,
                commission=200,
                logistics=180,
                storage_fee=40,
                penalty=0,
                acquiring_fee=20,
                advertising=0,
                cashback_commission_change=0,
                cost_price=700,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            WBAdvertStats(
                user_id=user.id,
                wb_account_id=wb_account.id,
                advert_id=44,
                campaign_name="Campaign top leaks",
                date=date(2026, 3, 12),
                nm_id=4004,
                spend=120,
            ),
        ]
    )
    db_session.commit()

    response = client.post(
        "/api/v1/dashboard/top-leaks",
        headers=_auth_headers(user),
        json={
            "account_id": wb_account.id,
            "period": {"from": "2026-03-01", "to": "2026-03-30"},
            "dimension": "sku",
            "limit": 5,
            "offset": 0,
            "sort": {"field": "gross_profit", "direction": "asc"},
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {"dimension", "total", "not_enough_data", "items"}
    assert payload["dimension"] == "sku"
    assert len(payload["items"]) >= 1
    assert payload["items"][0]["drr_pct"] == "12.00"


def test_dashboard_top_leaks_ignores_unattributed_and_zero_sku_rows(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-4-zero", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            KPIThresholds(user_id=user.id),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="",
                sku=None,
                sale_dt=date(2026, 3, 12),
                price=0,
                quantity=1,
                commission=0,
                logistics=49904,
                storage_fee=0,
                penalty=0,
                acquiring_fee=0,
                advertising=0,
                cashback_commission_change=0,
                cost_price=0,
                operation_type="logistics_delivery",
                payment_reason="Логистика",
                document_type="",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="5005",
                sku="ZERO-SKU",
                sale_dt=date(2026, 3, 13),
                price=0,
                quantity=1,
                commission=0,
                logistics=0,
                storage_fee=0,
                penalty=0,
                acquiring_fee=0,
                advertising=0,
                cashback_commission_change=0,
                cost_price=0,
                operation_type="reimbursement",
                payment_reason="Компенсация",
                document_type="",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="6006",
                sku="LOSS-SKU",
                sale_dt=date(2026, 3, 14),
                price=1000,
                quantity=1,
                commission=250,
                logistics=180,
                storage_fee=40,
                penalty=0,
                acquiring_fee=20,
                advertising=0,
                cashback_commission_change=0,
                cost_price=700,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
        ]
    )
    db_session.commit()

    response = client.post(
        "/api/v1/dashboard/top-leaks",
        headers=_auth_headers(user),
        json={
            "account_id": wb_account.id,
            "period": {"from": "2026-03-01", "to": "2026-03-30"},
            "dimension": "sku",
            "limit": 5,
            "offset": 0,
            "sort": {"field": "gross_profit", "direction": "asc"},
        },
    )

    assert response.status_code == 200
    payload = response.json()
    item_names = [item["name"] for item in payload["items"]]
    assert item_names == ["LOSS-SKU"]


def test_dashboard_top_leaks_excludes_stable_profitable_sku(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-leaks-only", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            KPIThresholds(user_id=user.id),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="7007",
                sku="LOSS-SKU",
                sale_dt=date(2026, 3, 14),
                price=1000,
                quantity=1,
                commission=250,
                logistics=180,
                storage_fee=40,
                penalty=0,
                acquiring_fee=20,
                advertising=0,
                cashback_commission_change=0,
                cost_price=700,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="8008",
                sku="STABLE-SKU",
                sale_dt=date(2026, 3, 15),
                price=1000,
                quantity=1,
                commission=100,
                logistics=80,
                storage_fee=0,
                penalty=0,
                acquiring_fee=10,
                advertising=0,
                cashback_commission_change=0,
                cost_price=300,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="9009",
                sku="WARN-SKU",
                sale_dt=date(2026, 3, 16),
                price=1000,
                quantity=1,
                commission=100,
                logistics=80,
                storage_fee=0,
                penalty=0,
                acquiring_fee=10,
                advertising=0,
                cashback_commission_change=0,
                cost_price=650,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
        ]
    )
    db_session.commit()

    response = client.post(
        "/api/v1/dashboard/top-leaks",
        headers=_auth_headers(user),
        json={
            "account_id": wb_account.id,
            "period": {"from": "2026-03-01", "to": "2026-03-30"},
            "dimension": "sku",
            "limit": 5,
            "offset": 0,
            "sort": {"field": "gross_profit", "direction": "asc"},
        },
    )

    assert response.status_code == 200
    payload = response.json()
    item_names = [item["name"] for item in payload["items"]]
    assert item_names == ["LOSS-SKU", "WARN-SKU"]
    assert payload["items"][1]["reason"] == "маржа ниже цели"
    assert payload["total"] == 2


def test_dashboard_sales_dynamics_uses_backend_ssot_and_returns_empty_days(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-dynamics", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="7007",
                sku="SKU-7007",
                sale_dt=date(2026, 4, 11),
                price=Decimal("66314.71"),
                quantity=1,
                commission=19488.75,
                logistics=0,
                storage_fee=0,
                penalty=0,
                acquiring_fee=1863.50,
                advertising=0,
                cashback_commission_change=0,
                cost_price=10210,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="7007",
                sku="SKU-7007",
                sale_dt=date(2026, 4, 11),
                price=Decimal("1829"),
                quantity=-1,
                commission=539.55,
                logistics=0,
                storage_fee=0,
                penalty=0,
                acquiring_fee=50.68,
                advertising=0,
                cashback_commission_change=0,
                cost_price=260,
                operation_type="return",
                payment_reason="Возврат",
                document_type="Возврат",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="7007",
                sku="SKU-7007",
                sale_dt=date(2026, 4, 11),
                price=0,
                quantity=1,
                commission=0,
                logistics=Decimal("12215.83"),
                storage_fee=0,
                penalty=0,
                acquiring_fee=0,
                advertising=0,
                cashback_commission_change=0,
                cost_price=11878,
                operation_type="logistics_delivery",
                payment_reason="Логистика",
                document_type="",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="7007",
                sku="SKU-7007",
                sale_dt=date(2026, 4, 11),
                price=0,
                quantity=2,
                commission=0,
                logistics=0,
                storage_fee=0,
                penalty=0,
                acquiring_fee=0,
                advertising=0,
                cashback_commission_change=0,
                cost_price=18314,
                operation_type="reimbursement",
                payment_reason="Возмещение издержек по перевозке/по складским операциям с товаром",
                document_type="",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="",
                sku=None,
                sale_dt=date(2026, 4, 11),
                price=0,
                quantity=1,
                commission=0,
                logistics=0,
                storage_fee=Decimal("1730.41"),
                penalty=0,
                acquiring_fee=0,
                advertising=0,
                cashback_commission_change=0,
                cost_price=None,
                operation_type="storage",
                payment_reason="Хранение",
                document_type="",
            ),
        ]
    )
    db_session.commit()

    response = client.post(
        "/api/v1/dashboard/sales-dynamics",
        headers=_auth_headers(user),
        json={
            "account_id": wb_account.id,
            "period": {"from": "2026-04-10", "to": "2026-04-12"},
            "bucket": "day",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {"currency", "bucket", "series", "ssot_version"}
    assert payload["currency"] == "RUB"
    assert payload["bucket"] == "day"
    assert [item["bucket_start"] for item in payload["series"]] == ["2026-04-10", "2026-04-11", "2026-04-12"]
    assert payload["series"][0] == {
        "bucket_start": "2026-04-10",
        "label": "10.04",
        "sales": "0",
        "revenue": "0",
        "expenses": "0",
        "cost": "0",
        "gross_profit": "0",
        "returns": "0",
    }
    assert payload["series"][1] == {
        "bucket_start": "2026-04-11",
        "label": "11.04",
        "sales": "66314.71",
        "revenue": "64485.71",
        "expenses": "44658.26",
        "cost": "9950.00",
        "gross_profit": "19827.45",
        "returns": "1829.00",
    }


def test_dashboard_sales_dynamics_reads_period_once_for_daily_buckets(db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-dynamics-query-count", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="7101",
                sku="SKU-7101",
                sale_dt=date(2026, 4, 10),
                price=1000,
                quantity=1,
                commission=100,
                logistics=80,
                storage_fee=0,
                penalty=0,
                acquiring_fee=10,
                advertising=0,
                cashback_commission_change=0,
                cost_price=500,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="7102",
                sku="SKU-7102",
                sale_dt=date(2026, 4, 11),
                price=700,
                quantity=1,
                commission=70,
                logistics=50,
                storage_fee=0,
                penalty=0,
                acquiring_fee=7,
                advertising=0,
                cashback_commission_change=0,
                cost_price=300,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
        ]
    )
    db_session.commit()
    user_id = user.id
    wb_account_id = wb_account.id

    select_statements: list[str] = []

    def capture_select(_conn, _cursor, statement, _parameters, _context, _executemany) -> None:
        if statement.lstrip().lower().startswith("select"):
            select_statements.append(statement)

    event.listen(db_session.bind, "before_cursor_execute", capture_select)
    try:
        response = DashboardSalesDynamicsService.build_dynamics(
            db_session,
            user_id=user_id,
            period_from=date(2026, 4, 10),
            period_to=date(2026, 4, 12),
            wb_account_id=wb_account_id,
            bucket="day",
        )
    finally:
        event.remove(db_session.bind, "before_cursor_execute", capture_select)

    assert len(response.series) == 3
    assert len(select_statements) <= 4


def test_dashboard_ads_mini_pnl_returns_totals_and_series(client, db_session) -> None:
    user = _create_user(db_session)
    wb_account = WBAccount(user_id=user.id, api_key="secret", seller_id="seller-5", is_active=True)
    db_session.add(wb_account)
    db_session.commit()
    db_session.refresh(wb_account)

    db_session.add_all(
        [
            SalesData(
                user_id=user.id,
                wb_account_id=wb_account.id,
                nm_id="5005",
                sku="SKU-5005",
                sale_dt=date(2026, 3, 10),
                price=1800,
                quantity=1,
                commission=200,
                logistics=120,
                storage_fee=30,
                penalty=0,
                acquiring_fee=15,
                advertising=0,
                cashback_commission_change=0,
                cost_price=900,
                operation_type="sale",
                payment_reason="Продажа",
                document_type="Продажа",
            ),
            WBAdvertStats(
                user_id=user.id,
                wb_account_id=wb_account.id,
                advert_id=55,
                campaign_name="Campaign ads",
                date=date(2026, 3, 10),
                nm_id=5005,
                spend=200,
            ),
        ]
    )
    db_session.commit()

    response = client.post(
        "/api/v1/dashboard/ads-mini-pnl",
        headers=_auth_headers(user),
        json={
            "account_id": wb_account.id,
            "period": {"from": "2026-03-01", "to": "2026-03-30"},
            "bucket": "week",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {"source", "has_data", "totals", "series"}
    assert payload["source"] == "WBAdvertStats"
    assert isinstance(payload["series"], list)
    assert payload["totals"]["profit_contribution"] == "335.00"
    assert payload["series"][1]["bucket_start"] == "2026-03-08"
    assert payload["series"][1]["gross_profit"] == "335.00"
