from datetime import date
from decimal import Decimal

import pytest
import requests
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.sales_data import SalesData
from app.models.sync_log import SyncLog
from app.models.user import User, UserGroup
from app.models.wb_account import WBAccount
from app.services.wb_finance_ledger import (
    FinanceReconciliationTotals,
    classify_finance_operation,
    normalize_finance_report_row,
    record_finance_reconciliation,
    reconcile_finance_totals,
)
from app.services.wb_stats_client import WBStatsClient
from app.utils.auth import get_password_hash


@pytest.fixture()
def finance_db_session(tmp_path):
    database_path = tmp_path / "finance-ledger.db"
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


def test_finance_report_sale_row_maps_to_sale_with_decimal_money() -> None:
    row = {
        "rrdId": 1232610467,
        "nmId": 211326314,
        "vendorCode": "К 306 без крышки",
        "subjectName": "Посуда и инвентарь",
        "brandName": "WB",
        "docTypeName": "Продажа",
        "sellerOperName": "Продажа",
        "saleDt": "2026-04-25T00:00:00Z",
        "quantity": 1,
        "retailPriceWithDisc": "1919.95",
        "retailAmount": "1919.95",
        "forPay": "1353.56",
        "ppvzSalesCommission": "566.39",
        "acquiringFee": "0",
        "deliveryService": "0",
        "paidStorage": "0",
        "deduction": "0",
        "paidAcceptance": "0",
        "penalty": "0",
        "additionalPayment": "0",
        "cashbackCommissionChange": "0",
        "srid": "eAs.if52a3361cd0b3b8a97cd0a28ca6f64e7.0.1",
    }

    normalized = normalize_finance_report_row(row, cost_price=Decimal("1000"))

    assert normalized["wb_rrd_id"] == "1232610467"
    assert normalized["srid"] == "eAs.if52a3361cd0b3b8a97cd0a28ca6f64e7.0.1"
    assert normalized["operation_type"] == "sale"
    assert normalized["price"] == Decimal("1919.95")
    assert normalized["retail_amount"] == Decimal("1919.95")
    assert normalized["for_pay_amount"] == Decimal("1353.56")
    assert normalized["commission"] == Decimal("566.39")
    assert normalized["classification_confidence"] == Decimal("1.00")
    assert normalized["is_pnl_included"] is True
    assert normalized["needs_classification_review"] is False
    assert normalized["source_api"] == "finance_v1_sales_reports_detailed"


def test_sale_like_finance_row_without_operation_names_is_inferred_sale() -> None:
    row = {
        "rrdId": 123,
        "nmId": 211326314,
        "vendorCode": "К 306 без крышки",
        "docTypeName": "",
        "sellerOperName": "",
        "saleDt": "2026-04-25T00:00:00Z",
        "quantity": 1,
        "retailPriceWithDisc": "1919.95",
        "retailAmount": "1919.95",
        "forPay": "1353.56",
        "ppvzSalesCommission": "566.39",
        "srid": "sale-like-srid",
    }

    classification = classify_finance_operation(row)

    assert classification.operation_type == "sale_inferred"
    assert classification.confidence == Decimal("0.70")
    assert classification.is_pnl_included is True
    assert classification.needs_review is True
    assert "sale_like" in classification.reason


def test_money_row_without_clear_meaning_is_unclassified_money_flow() -> None:
    row = {
        "rrdId": 456,
        "nmId": "",
        "vendorCode": "",
        "docTypeName": "",
        "sellerOperName": "",
        "rrDate": "2026-04-25",
        "quantity": 0,
        "retailPriceWithDisc": "0",
        "retailAmount": "0",
        "forPay": "0",
        "deduction": "120.50",
    }

    normalized = normalize_finance_report_row(row)

    assert normalized["operation_type"] == "unclassified_money_flow"
    assert normalized["deduction"] == Decimal("120.50")
    assert normalized["is_pnl_included"] is False
    assert normalized["needs_classification_review"] is True


def test_finance_row_uses_report_date_for_period_accounting() -> None:
    """Расходы WB должны учитываться по rrDate, даже если saleDt была раньше."""
    row = {
        "rrdId": 789,
        "nmId": 211326314,
        "vendorCode": "К 306 без крышки",
        "docTypeName": "",
        "sellerOperName": "Коррекция логистики",
        "saleDt": "2026-03-25T00:00:00Z",
        "rrDate": "2026-04-04T00:00:00Z",
        "quantity": 0,
        "retailPriceWithDisc": "0",
        "retailAmount": "0",
        "forPay": "0",
        "deliveryService": "47.61",
    }

    normalized = normalize_finance_report_row(row)

    assert normalized["operation_type"] == "logistics_correction"
    assert normalized["sale_dt"] == date(2026, 4, 4)


def test_reconcile_finance_totals_detects_mismatch() -> None:
    local = FinanceReconciliationTotals(
        retail_amount_sum=Decimal("1000.00"),
        for_pay_sum=Decimal("700.00"),
        delivery_service_sum=Decimal("50.00"),
        paid_storage_sum=Decimal("10.00"),
        paid_acceptance_sum=Decimal("5.00"),
        deduction_sum=Decimal("0.00"),
        penalty_sum=Decimal("0.00"),
        additional_payment_sum=Decimal("0.00"),
    )
    wb = FinanceReconciliationTotals(
        retail_amount_sum=Decimal("1000.00"),
        for_pay_sum=Decimal("705.00"),
        delivery_service_sum=Decimal("50.00"),
        paid_storage_sum=Decimal("10.00"),
        paid_acceptance_sum=Decimal("5.00"),
        deduction_sum=Decimal("0.00"),
        penalty_sum=Decimal("0.00"),
        additional_payment_sum=Decimal("0.00"),
    )

    result = reconcile_finance_totals(local, wb, absolute_tolerance=Decimal("1.00"), relative_tolerance=Decimal("0.001"))

    assert result.status == "reconciliation_failed"
    assert result.mismatches == {"for_pay_sum": Decimal("-5.00")}


def test_record_finance_reconciliation_writes_sync_log(finance_db_session) -> None:
    user = User(
        email="finance-ledger@example.com",
        password_hash=get_password_hash("test-password-123"),
        is_admin=False,
        user_group=UserGroup.FREE,
        is_superadmin=False,
        is_active=True,
        onboarding_completed=True,
    )
    finance_db_session.add(user)
    finance_db_session.commit()
    finance_db_session.refresh(user)

    account = WBAccount(user_id=user.id, api_key="secret", seller_id="ledger", is_active=True)
    finance_db_session.add(account)
    finance_db_session.commit()
    finance_db_session.refresh(account)

    finance_db_session.add(
        SalesData(
            user_id=user.id,
            wb_account_id=account.id,
            wb_rrd_id="1001",
            source_api="finance_v1_sales_reports_detailed",
            sale_dt=date(2026, 4, 10),
            nm_id="211326314",
            sku="SKU-1",
            price=Decimal("1000.00"),
            retail_amount=Decimal("1000.00"),
            quantity=1,
            for_pay_amount=Decimal("700.00"),
            delivery_service=Decimal("10.00"),
            storage_fee=Decimal("5.00"),
            paid_acceptance=Decimal("3.00"),
            deduction=Decimal("2.00"),
            penalty=Decimal("1.00"),
            additional_payment=Decimal("4.00"),
            commission=Decimal("300.00"),
            logistics=Decimal("13.00"),
            delivery_rub=Decimal("10.00"),
            operation_type="sale",
            is_pnl_included=True,
        )
    )
    finance_db_session.commit()

    result = record_finance_reconciliation(
        finance_db_session,
        wb_account_id=account.id,
        date_from=date(2026, 4, 1),
        date_to=date(2026, 4, 30),
        api_rows=[
            {
                "rrdId": 1001,
                "retailAmount": "1000.00",
                "forPay": "700.00",
                "deliveryService": "10.00",
                "paidStorage": "5.00",
                "paidAcceptance": "3.00",
                "deduction": "2.00",
                "penalty": "1.00",
                "additionalPayment": "4.00",
            }
        ],
    )

    log = finance_db_session.query(SyncLog).filter(SyncLog.endpoint == "finance_reconciliation").one()
    assert result.status == "reconciled"
    assert log.status == "success"
    assert log.error_code == "reconciled"
    assert log.records_fetched == 1


def test_sync_stats_client_uses_finance_api_for_sales_report(monkeypatch) -> None:
    captured = {}

    class Response:
        status_code = 204
        content = b""
        headers = {}
        text = ""

        def raise_for_status(self) -> None:
            return None

    def fake_post(endpoint, json, timeout):
        captured["endpoint"] = endpoint
        captured["json"] = json
        captured["timeout"] = timeout
        return Response()

    client = WBStatsClient("test-token")
    monkeypatch.setattr(client.session, "post", fake_post)

    rows = client.get_sales_report(date_from=date(2026, 4, 1).isoformat(), date_to=date(2026, 4, 2).isoformat())

    assert rows == []
    assert captured["endpoint"].endswith("/api/finance/v1/sales-reports/detailed")
    assert "/api/v5/supplier/reportDetailByPeriod" not in captured["endpoint"]
    assert captured["json"]["period"] == "daily"
    assert captured["json"]["rrdId"] == 0


def test_sync_stats_client_reports_missing_finance_scope(monkeypatch) -> None:
    class Response:
        status_code = 401
        content = b'{"detail":"token scope not allowed"}'
        headers = {}
        text = '{"detail":"token scope not allowed"}'

        def raise_for_status(self) -> None:
            raise AssertionError("scope error should be handled before generic raise_for_status")

    def fake_post(endpoint, json, timeout):
        return Response()

    client = WBStatsClient("test-token")
    monkeypatch.setattr(client.session, "post", fake_post)

    with pytest.raises(requests.exceptions.HTTPError) as exc_info:
        client.get_sales_report(date_from="2026-04-01", date_to="2026-04-02")

    assert "Финансы" in str(exc_info.value)
