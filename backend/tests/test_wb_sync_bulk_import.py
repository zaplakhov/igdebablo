from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.models.cost_price import CostPrice
from app.models.sales_data import SalesData
from app.models.sync_log import SyncLog
from app.models.user import User, UserGroup
from app.models.wb_account import WBAccount
from app.tasks.wb_history_sync import sync_chunk
from app.utils.auth import get_password_hash


@pytest.fixture()
def wb_sync_db_session(tmp_path):
    database_path = tmp_path / "wb-sync-bulk.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)

    User.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    SalesData.__table__.create(bind=engine, checkfirst=True)
    CostPrice.__table__.create(bind=engine, checkfirst=True)
    SyncLog.__table__.create(bind=engine, checkfirst=True)

    session = session_local()
    try:
        yield session
    finally:
        session.close()
        SyncLog.__table__.drop(bind=engine, checkfirst=True)
        CostPrice.__table__.drop(bind=engine, checkfirst=True)
        SalesData.__table__.drop(bind=engine, checkfirst=True)
        WBAccount.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)


def _create_account(db):
    user = User(
        email="wb-sync-bulk@example.com",
        password_hash=get_password_hash("test-password-123"),
        is_admin=False,
        user_group=UserGroup.FREE,
        is_superadmin=False,
        is_active=True,
        onboarding_completed=True,
    )
    db.add(user)
    db.flush()

    account = WBAccount(user_id=user.id, api_key="secret", seller_id="bulk-sync", is_active=True)
    db.add(account)
    db.flush()
    return user, account


def _finance_row(rrd_id: int, nm_id: str, sku: str, retail_amount: str = "1000.00") -> dict:
    return {
        "rrdId": rrd_id,
        "nmId": nm_id,
        "vendorCode": sku,
        "subjectName": "Тестовая категория",
        "brandName": "WB",
        "docTypeName": "Продажа",
        "sellerOperName": "Продажа",
        "rrDate": "2026-04-10",
        "saleDt": "2026-04-10T00:00:00Z",
        "quantity": 1,
        "retailPriceWithDisc": retail_amount,
        "retailAmount": retail_amount,
        "forPay": "700.00",
        "ppvzSalesCommission": "300.00",
        "acquiringFee": "0",
        "deliveryService": "0",
        "paidStorage": "0",
        "deduction": "0",
        "paidAcceptance": "0",
        "penalty": "0",
        "additionalPayment": "0",
        "cashbackCommissionChange": "0",
        "srid": f"srid-{rrd_id}",
    }


class _SinglePageStatsClient:
    def __init__(self, rows):
        self.rows = rows

    def get_sales_report(self, **_kwargs):
        return self.rows


def _count_selects(engine):
    statements = []

    def before_cursor_execute(_conn, _cursor, statement, _parameters, _context, _executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    return statements, before_cursor_execute


def test_sync_chunk_bulk_upserts_finance_rows_without_per_row_selects(wb_sync_db_session) -> None:
    user, account = _create_account(wb_sync_db_session)
    wb_sync_db_session.add(
        SalesData(
            user_id=user.id,
            wb_account_id=account.id,
            wb_rrd_id="1001",
            source_api="finance_v1_sales_reports_detailed",
            sale_dt=date(2026, 4, 10),
            nm_id="old-nm",
            sku="OLD",
            price=Decimal("500.00"),
            retail_amount=Decimal("500.00"),
            quantity=1,
            commission=Decimal("100.00"),
            logistics=Decimal("0.00"),
            delivery_rub=Decimal("0.00"),
            for_pay_amount=Decimal("400.00"),
            operation_type="sale",
            is_pnl_included=True,
        )
    )
    wb_sync_db_session.commit()

    client = _SinglePageStatsClient(
        [
            _finance_row(1001, "111", "SKU-1", "1100.00"),
            _finance_row(1002, "222", "SKU-2", "1200.00"),
            _finance_row(1003, "333", "SKU-3", "1300.00"),
        ]
    )
    engine = wb_sync_db_session.get_bind()
    select_statements, listener = _count_selects(engine)

    try:
        processed = sync_chunk(
            wb_sync_db_session,
            client,
            account,
            date(2026, 4, 1),
            date(2026, 4, 30),
            task_id=1,
        )
    finally:
        event.remove(engine, "before_cursor_execute", listener)

    assert processed == 3
    assert wb_sync_db_session.query(SalesData).count() == 3
    updated = wb_sync_db_session.query(SalesData).filter(SalesData.wb_rrd_id == "1001").one()
    assert updated.nm_id == "111"
    assert updated.price == Decimal("1100.00")
    assert len(select_statements) <= 2


def test_apply_cost_prices_to_sales_period_uses_constant_queries(wb_sync_db_session) -> None:
    from app.services.wb_sales_importer import apply_cost_prices_to_sales_period

    user, account = _create_account(wb_sync_db_session)
    wb_sync_db_session.add_all(
        [
            CostPrice(user_id=user.id, sku="SKU-1", cost_price=Decimal("40.00")),
            CostPrice(user_id=user.id, sku="2002", cost_price=Decimal("30.00")),
            SalesData(
                user_id=user.id,
                wb_account_id=account.id,
                nm_id="1001",
                sku="SKU-1",
                sale_dt=date(2026, 4, 10),
                price=Decimal("100.00"),
                quantity=2,
                commission=Decimal("10.00"),
                logistics=Decimal("5.00"),
                operation_type="sale",
                is_pnl_included=True,
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=account.id,
                nm_id="2002",
                sku="OTHER",
                sale_dt=date(2026, 4, 11),
                price=Decimal("120.00"),
                quantity=1,
                commission=Decimal("12.00"),
                logistics=Decimal("6.00"),
                operation_type="sale_inferred",
                is_pnl_included=True,
            ),
            SalesData(
                user_id=user.id,
                wb_account_id=account.id,
                nm_id="3003",
                sku="SKU-1",
                sale_dt=date(2026, 4, 12),
                price=Decimal("90.00"),
                quantity=-1,
                commission=Decimal("9.00"),
                logistics=Decimal("4.00"),
                operation_type="return",
                is_pnl_included=True,
            ),
        ]
    )
    wb_sync_db_session.commit()

    engine = wb_sync_db_session.get_bind()
    select_statements, listener = _count_selects(engine)
    try:
        result = apply_cost_prices_to_sales_period(
            wb_sync_db_session,
            user_id=user.id,
            wb_account_id=account.id,
            date_from=date(2026, 4, 1),
            date_to=date(2026, 4, 30),
            operation_types=("sale", "sale_inferred"),
        )
    finally:
        event.remove(engine, "before_cursor_execute", listener)

    assert result.updated_count == 2
    assert result.matches_by_sku == 1
    assert result.matches_by_nm_id == 1
    assert len(select_statements) <= 2

    rows = {row.nm_id: row for row in wb_sync_db_session.query(SalesData).all()}
    assert rows["1001"].cost_price == Decimal("80.00")
    assert rows["1001"].profit == Decimal("105.00")
    assert rows["2002"].cost_price == Decimal("30.00")
    assert rows["3003"].cost_price is None
