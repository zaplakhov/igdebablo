from datetime import date
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.models.cost_price import CostPrice
from app.models.idempotency_record import IdempotencyRecord
from app.models.sales_data import SalesData
from app.models.sync_task import SyncTask
from app.models.user import User
from app.models.wb_account import WBAccount
from app.models.wb_advert_stats import WBAdvertStats
from app.tasks import wb_period_sync


def test_period_sync_rolls_back_after_noncritical_advertising_db_failure(tmp_path, monkeypatch) -> None:
    database_path = tmp_path / "wb-period-sync-task.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    User.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    SyncTask.__table__.create(bind=engine, checkfirst=True)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE idempotency_records (
                    id INTEGER PRIMARY KEY,
                    idempotency_key VARCHAR(255) NOT NULL UNIQUE,
                    task_type VARCHAR(50) NOT NULL,
                    wb_account_id INTEGER NOT NULL,
                    date_from DATE NOT NULL,
                    date_to DATE NOT NULL,
                    status VARCHAR(50) NOT NULL,
                    result JSON,
                    records_processed INTEGER DEFAULT 0,
                    records_imported INTEGER DEFAULT 0,
                    error_message TEXT,
                    started_at DATETIME,
                    completed_at DATETIME,
                    expires_at DATETIME,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME
                )
                """
            )
        )
    SalesData.__table__.create(bind=engine, checkfirst=True)
    CostPrice.__table__.create(bind=engine, checkfirst=True)
    WBAdvertStats.__table__.create(bind=engine, checkfirst=True)

    setup_db = session_local()
    try:
        user = User(
            email="period-sync@example.com",
            password_hash="hash",
            is_active=True,
            onboarding_completed=True,
        )
        setup_db.add(user)
        setup_db.commit()
        setup_db.refresh(user)

        wb_account = WBAccount(
            user_id=user.id,
            api_key="encrypted-token",
            seller_id="seller-1",
            is_active=True,
        )
        setup_db.add(wb_account)
        setup_db.commit()
        setup_db.refresh(wb_account)
        account_id = wb_account.id
    finally:
        setup_db.close()

    sync_db = session_local()
    monkeypatch.setattr(wb_period_sync, "get_sync_db", lambda: sync_db)
    monkeypatch.setattr(wb_period_sync, "get_distributed_lock", lambda: None)

    async def fake_sync_sales_data(db, wb_account_id, date_from, date_to):
        return 0

    async def failing_advertising_sync(db, wb_account, date_from, date_to):
        duplicate = {
            "user_id": wb_account.user_id,
            "wb_account_id": wb_account.id,
            "advert_id": 777,
            "campaign_name": "Duplicate",
            "date": date_from,
            "nm_id": 123,
            "views": 1,
            "clicks": 1,
            "ctr": Decimal("100"),
            "spend": Decimal("1"),
        }
        db.add(WBAdvertStats(**duplicate))
        db.commit()
        db.add(WBAdvertStats(**duplicate))
        db.commit()

    monkeypatch.setattr(wb_period_sync.WBSyncService, "sync_sales_data", fake_sync_sales_data)
    monkeypatch.setattr(
        wb_period_sync.AdvertisingSyncService,
        "sync_advertising_expenses",
        failing_advertising_sync,
    )

    wb_period_sync.sync_wb_period(
        task_id=None,
        wb_account_id=account_id,
        date_from=date(2026, 4, 10),
        date_to=date(2026, 4, 10),
        force=True,
    )

    verify_db = session_local()
    try:
        record = verify_db.query(IdempotencyRecord).one()
        assert record.status == "completed"
        assert record.records_imported == 0
    finally:
        verify_db.close()
        WBAdvertStats.__table__.drop(bind=engine, checkfirst=True)
        CostPrice.__table__.drop(bind=engine, checkfirst=True)
        SalesData.__table__.drop(bind=engine, checkfirst=True)
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS idempotency_records"))
        SyncTask.__table__.drop(bind=engine, checkfirst=True)
        WBAccount.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)
