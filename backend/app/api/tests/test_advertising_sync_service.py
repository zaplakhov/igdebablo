import asyncio
from datetime import date
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.models.user import User
from app.models.wb_account import WBAccount
from app.models.wb_advert_stats import WBAdvertStats
from app.services.advertising_sync_service import AdvertisingSyncService


def test_save_advertising_stats_aggregates_nested_nm_rows_by_unique_key(tmp_path) -> None:
    database_path = tmp_path / "advertising-sync-service.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    User.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    WBAdvertStats.__table__.create(bind=engine, checkfirst=True)

    db = session_local()
    try:
        user = User(
            email="adv-sync@example.com",
            password_hash="hash",
            is_active=True,
            onboarding_completed=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        wb_account = WBAccount(
            user_id=user.id,
            api_key="encrypted-token",
            seller_id="seller-1",
            is_active=True,
        )
        db.add(wb_account)
        db.commit()
        db.refresh(wb_account)

        stats = {"total_advertising": Decimal(0)}
        save_stats = asyncio.run(
            AdvertisingSyncService._save_advertising_stats(
                db=db,
                wb_account=wb_account,
                campaigns=[{"advertId": 123, "name": "Тестовая кампания"}],
                date_from=date(2026, 4, 10),
                date_to=date(2026, 4, 10),
                stats=stats,
                advertising_stats=[
                    {
                        "advertId": 123,
                        "days": [
                            {
                                "date": "2026-04-10T00:00:00Z",
                                "apps": [
                                    {
                                        "appType": 1,
                                        "nm": [
                                            {
                                                "nmId": 111,
                                                "views": 10,
                                                "clicks": 2,
                                                "ctr": 20,
                                                "sum": 123.45,
                                            }
                                        ],
                                    },
                                    {
                                        "appType": 32,
                                        "nm": [
                                            {
                                                "nmId": 111,
                                                "views": 5,
                                                "clicks": 1,
                                                "ctr": 20,
                                                "sum": 67.89,
                                            }
                                        ],
                                    },
                                ],
                            }
                        ],
                    }
                ],
            )
        )

        row = db.query(WBAdvertStats).one()
        assert save_stats == {
            "records_saved": 1,
            "records_created": 1,
            "records_updated": 0,
            "records_deleted": 0,
        }
        assert row.nm_id == 111
        assert row.spend == Decimal("191.34")
        assert row.views == 15
        assert row.clicks == 3
        assert stats["total_advertising"] == Decimal("191.34")
    finally:
        db.close()
        WBAdvertStats.__table__.drop(bind=engine, checkfirst=True)
        WBAccount.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)


def test_save_advertising_stats_accepts_ctr_above_legacy_numeric_limit(tmp_path) -> None:
    database_path = tmp_path / "advertising-sync-service-ctr.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    User.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    WBAdvertStats.__table__.create(bind=engine, checkfirst=True)

    db = session_local()
    try:
        user = User(
            email="adv-sync-ctr@example.com",
            password_hash="hash",
            is_active=True,
            onboarding_completed=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        wb_account = WBAccount(
            user_id=user.id,
            api_key="encrypted-token",
            seller_id="seller-1",
            is_active=True,
        )
        db.add(wb_account)
        db.commit()
        db.refresh(wb_account)

        stats = {"total_advertising": Decimal(0)}
        save_stats = asyncio.run(
            AdvertisingSyncService._save_advertising_stats(
                db=db,
                wb_account=wb_account,
                campaigns=[{"advertId": 124, "name": "Кампания с высоким CTR"}],
                date_from=date(2026, 4, 10),
                date_to=date(2026, 4, 10),
                stats=stats,
                advertising_stats=[
                    {
                        "advertId": 124,
                        "days": [
                            {
                                "date": "2026-04-10",
                                "apps": [
                                    {
                                        "appType": 1,
                                        "nm": [
                                            {
                                                "nmId": 222,
                                                "views": 1,
                                                "clicks": 0,
                                                "ctr": "1234.56789",
                                                "sum": 10,
                                            }
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            )
        )

        row = db.query(WBAdvertStats).one()
        assert save_stats["records_saved"] == 1
        assert WBAdvertStats.__table__.c.ctr.type.precision == 10
        assert WBAdvertStats.__table__.c.ctr.type.scale == 4
        assert row.ctr == Decimal("1234.5679")
    finally:
        db.close()
        WBAdvertStats.__table__.drop(bind=engine, checkfirst=True)
        WBAccount.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)


def test_save_advertising_stats_replaces_existing_period_rows(tmp_path) -> None:
    database_path = tmp_path / "advertising-sync-service-replace.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    User.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    WBAdvertStats.__table__.create(bind=engine, checkfirst=True)

    db = session_local()
    try:
        user = User(
            email="adv-sync-replace@example.com",
            password_hash="hash",
            is_active=True,
            onboarding_completed=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        wb_account = WBAccount(
            user_id=user.id,
            api_key="encrypted-token",
            seller_id="seller-1",
            is_active=True,
        )
        db.add(wb_account)
        db.commit()
        db.refresh(wb_account)

        db.add_all(
            [
                WBAdvertStats(
                    user_id=user.id,
                    wb_account_id=wb_account.id,
                    advert_id=123,
                    campaign_name="Старая общая строка",
                    date=date(2026, 4, 10),
                    nm_id=None,
                    views=100,
                    clicks=10,
                    ctr=Decimal("10"),
                    spend=Decimal("500"),
                ),
                WBAdvertStats(
                    user_id=user.id,
                    wb_account_id=wb_account.id,
                    advert_id=999,
                    campaign_name="Другой период",
                    date=date(2026, 4, 9),
                    nm_id=None,
                    views=1,
                    clicks=0,
                    ctr=None,
                    spend=Decimal("50"),
                ),
            ]
        )
        db.commit()

        stats = {"total_advertising": Decimal(0)}
        save_stats = asyncio.run(
            AdvertisingSyncService._save_advertising_stats(
                db=db,
                wb_account=wb_account,
                campaigns=[{"advertId": 123, "name": "Новая детальная кампания"}],
                date_from=date(2026, 4, 10),
                date_to=date(2026, 4, 10),
                stats=stats,
                advertising_stats=[
                    {
                        "advertId": 123,
                        "days": [
                            {
                                "date": "2026-04-10",
                                "apps": [
                                    {
                                        "appType": 1,
                                        "nm": [
                                            {
                                                "nmId": 111,
                                                "views": 10,
                                                "clicks": 2,
                                                "ctr": 20,
                                                "sum": 123.45,
                                            }
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            )
        )

        rows = db.query(WBAdvertStats).order_by(WBAdvertStats.date, WBAdvertStats.advert_id).all()
        assert save_stats == {
            "records_saved": 1,
            "records_created": 1,
            "records_updated": 0,
            "records_deleted": 1,
        }
        assert len(rows) == 2
        assert rows[0].advert_id == 999
        assert rows[0].spend == Decimal("50.00")
        assert rows[1].advert_id == 123
        assert rows[1].nm_id == 111
        assert rows[1].spend == Decimal("123.45")
    finally:
        db.close()
        WBAdvertStats.__table__.drop(bind=engine, checkfirst=True)
        WBAccount.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)
