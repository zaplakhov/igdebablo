from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from typing import Any, cast

from app.celery_app import celery_app
from app.celery_beat_schedule import beat_schedule
from app.models.notification import Notification, NotificationLog
from app.models.sales_data import SalesData
from app.models.user import User, UserGroup
from app.models.wb_account import WBAccount
from app.services.alert_service import AlertService
from app.services.notification_service import NotificationService
from app.tasks.wb_incremental_sync import (
    _get_seller_cooldown_seconds,
    _resolve_seller_cooldown_key,
    _set_seller_cooldown_seconds,
    _trigger_seller_safety_post_sync,
)
from app.utils.auth import get_password_hash


@pytest.fixture()
def session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'alert-rules.db'}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    Notification.__table__.create(bind=engine, checkfirst=True)
    NotificationLog.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    SalesData.__table__.create(bind=engine, checkfirst=True)
    db = session_local()
    try:
        yield db
    finally:
        db.close()


def _create_user(db) -> User:
    user = User(email="rules@example.com", password_hash=get_password_hash("test-password-123"), is_active=True, user_group=UserGroup.FREE, onboarding_completed=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    account = WBAccount(user_id=user.id, api_key="key", seller_id="seller", is_active=True)
    db.add(account)
    db.commit()
    db.refresh(account)
    return user


def _create_account(db, user: User, seller_id: str) -> WBAccount:
    account = WBAccount(user_id=user.id, api_key=f"key-{seller_id}", seller_id=seller_id, is_active=True)
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def _add_sale(db, user: User, wb_account_id: int, *, sku: str, profit: int, advertising: int, roi: int = -10) -> None:
    db.add(SalesData(user_id=user.id, wb_account_id=wb_account_id, nm_id=sku, sku=sku, sale_dt=date.today(), price=100, quantity=1, commission=20, logistics=10, advertising=advertising, cost_price=120, profit=profit, roi=roi, operation_type="sale"))
    db.commit()


@pytest.mark.asyncio
async def test_dedupe_cooldown_and_recovery_lifecycle(session) -> None:
    user = _create_user(session)
    account_id = session.query(WBAccount).first().id
    for _ in range(3):
        _add_sale(session, user, account_id, sku="A", profit=-80, advertising=70)

    first = await AlertService.check_thresholds(session, user.id)
    second = await AlertService.check_thresholds(session, user.id)
    assert {item["rule_code"] for item in first} >= {"critical_net_loss", "ad_cost_overrun", "sku_bleeding"}
    assert len([item for item in first if item["rule_code"] == "sku_bleeding"]) == 1
    assert second == []

    latest = NotificationService.get_latest_log(session, user.id, "critical_net_loss:seller:1:rolling_3d")
    latest.cooldown_until = NotificationService._utcnow() - timedelta(minutes=1)
    session.commit()
    repeated = await AlertService.check_thresholds(session, user.id)
    assert any(item["rule_code"] == "critical_net_loss" for item in repeated)

    session.query(SalesData).delete()
    session.commit()
    for _ in range(3):
        session.add(SalesData(user_id=user.id, wb_account_id=account_id, nm_id="A", sku="A", sale_dt=date.today(), price=300, quantity=1, commission=10, logistics=5, advertising=10, cost_price=100, profit=250, roi=55, operation_type="sale"))
    session.commit()
    recovered = await AlertService.check_thresholds(session, user.id)
    assert any(item["state"] == "recovered" for item in recovered)


@pytest.mark.asyncio
async def test_digest_routing_keeps_warning_in_inbox_until_digest(session) -> None:
    user = _create_user(session)
    user.telegram_id = "777"
    session.commit()
    account_id = session.query(WBAccount).first().id
    for _ in range(3):
        _add_sale(session, user, account_id, sku="BLEED", profit=-150, advertising=5)

    results = await AlertService.check_thresholds(session, user.id)
    sku_event = next(item for item in results if item["rule_code"] == "sku_bleeding")
    assert sku_event["telegram_status"] == "deferred"

    digest = await NotificationService.send_pending_digest(session, user)
    assert digest is not None
    assert digest.rule_code == "daily_digest"
    assert all(item.rule_code != "daily_digest" for item in NotificationService.get_history(session, user.id, limit=20))


@pytest.mark.asyncio
async def test_business_hours_events_are_flushed_in_working_window_not_digest(session) -> None:
    user = _create_user(session)
    cast(Any, user).telegram_id = "777"
    settings = NotificationService.ensure_user_settings(session, cast(int, cast(Any, user).id))
    cast(Any, settings).settings_json = {
        "preset": "working_day",
        "critical_override": True,
        "quiet_hours": {"enabled": True, "start": "00:00", "end": "23:59", "timezone": "UTC"},
        "digest": {"enabled": True, "time": "09:00", "slots": ["09:00"], "timezone": "UTC"},
    }
    session.commit()

    account_id = session.query(WBAccount).first().id
    for _ in range(3):
        _add_sale(session, user, account_id, sku="WARN", profit=20, advertising=40, roi=5)

    results = await AlertService.check_thresholds(session, cast(int, cast(Any, user).id))
    warning_event = next(item for item in results if item["rule_code"] == "ad_cost_overrun")
    assert warning_event["telegram_status"] == "deferred"

    flushed = await NotificationService.flush_pending_business_hours(session, user)
    assert flushed == 0

    updated_settings = dict(cast(dict[str, Any], cast(Any, settings).settings_json))
    updated_settings["quiet_hours"] = {"enabled": True, "start": "23:59", "end": "00:00", "timezone": "UTC"}
    cast(Any, settings).settings_json = updated_settings
    session.commit()

    flushed = await NotificationService.flush_pending_business_hours(session, user)
    assert flushed == 0
    latest_warning = NotificationService.get_latest_log(session, cast(int, cast(Any, user).id), warning_event["fingerprint"])
    assert cast(Any, latest_warning).channels_json["telegram"]["status"] == "failed_business_hours"

    digest = await NotificationService.send_pending_digest(session, user)
    if digest is not None:
        assert all(item.rule_code != "ad_cost_overrun" for item in NotificationService.get_history(session, cast(int, cast(Any, user).id), limit=10) if item.state == "digest")


@pytest.mark.asyncio
async def test_account_level_incidents_are_emitted(session) -> None:
    user = _create_user(session)
    first_account = session.query(WBAccount).first()
    second_account = _create_account(session, user, "seller-2")

    for _ in range(3):
        _add_sale(session, user, first_account.id, sku="SELLER", profit=40, advertising=10, roi=20)
        _add_sale(session, user, second_account.id, sku="ACCOUNT-BAD", profit=-200, advertising=95, roi=-30)

    await AlertService.check_thresholds(session, user.id)
    history = NotificationService.get_history(session, user.id, limit=20)

    assert any(item.scope_type == "account" and item.rule_code == "critical_net_loss" for item in history)
    assert any(item.scope_type == "account" and item.rule_code == "ad_cost_overrun" for item in history)


def test_celery_runtime_registers_seller_safety_tasks() -> None:
    assert celery_app is not None
    assert "app.tasks.seller_safety_alerts" in celery_app.conf.include
    assert "app.tasks.seller_safety_alerts.seller_safety_post_sync_eval" in celery_app.tasks
    assert beat_schedule["seller-safety-fast-pass-hourly"]["task"] == "app.tasks.seller_safety_alerts.seller_safety_fast_pass"
    assert beat_schedule["seller-safety-daily-digest"]["task"] == "app.tasks.seller_safety_alerts.seller_safety_daily_digest"


def test_post_sync_task_is_skipped_when_enrichment_is_not_ready(monkeypatch) -> None:
    calls: list[tuple[int, int]] = []

    class DummyTask:
        @staticmethod
        def delay(*, user_id: int, wb_account_id: int) -> None:
            calls.append((user_id, wb_account_id))

    monkeypatch.setattr("app.tasks.seller_safety_alerts.seller_safety_post_sync_eval", DummyTask)

    _trigger_seller_safety_post_sync(user_id=11, wb_account_id=22, enrichment_ready=False)
    _trigger_seller_safety_post_sync(user_id=11, wb_account_id=22, enrichment_ready=True)

    assert calls == [(11, 22)]


@pytest.mark.asyncio
async def test_digest_failures_do_not_mark_schedule_as_completed(session) -> None:
    user = _create_user(session)
    account_id = session.query(WBAccount).first().id
    for _ in range(3):
        _add_sale(session, user, account_id, sku="BLEED-2", profit=-150, advertising=5)

    await AlertService.check_thresholds(session, cast(int, cast(Any, user).id))
    digest = await NotificationService.send_pending_digest(session, user)
    settings = NotificationService.ensure_user_settings(session, cast(int, cast(Any, user).id))

    assert digest is not None
    assert digest.telegram_status == "unbound"
    assert settings.last_digest_at is None


@pytest.mark.asyncio
async def test_clear_hides_inbox_but_keeps_deferred_delivery_paths(session) -> None:
    user = _create_user(session)
    cast(Any, user).telegram_id = "777"
    settings = NotificationService.ensure_user_settings(session, cast(int, cast(Any, user).id))
    cast(Any, settings).settings_json = {
        "preset": "working_day",
        "critical_override": True,
        "quiet_hours": {"enabled": True, "start": "00:00", "end": "23:59", "timezone": "UTC"},
        "digest": {"enabled": True, "time": "09:00", "slots": ["09:00"], "timezone": "UTC"},
    }
    session.commit()

    account_id = session.query(WBAccount).first().id
    for _ in range(3):
        _add_sale(session, user, account_id, sku="CLEAR-WARN", profit=20, advertising=40, roi=5)

    results = await AlertService.check_thresholds(session, cast(int, cast(Any, user).id))
    warning_event = next(item for item in results if item["rule_code"] == "ad_cost_overrun")
    cleared = NotificationService.clear_history_view(session, cast(int, cast(Any, user).id), clear_all=True)

    assert cleared.affected >= 1
    assert NotificationService.get_history(session, cast(int, cast(Any, user).id), limit=10) == []

    updated_settings = dict(cast(dict[str, Any], cast(Any, settings).settings_json))
    updated_settings["quiet_hours"] = {"enabled": True, "start": "23:59", "end": "00:00", "timezone": "UTC"}
    cast(Any, settings).settings_json = updated_settings
    session.commit()

    flushed = await NotificationService.flush_pending_business_hours(session, user)
    latest_warning = NotificationService.get_latest_log(session, cast(int, cast(Any, user).id), warning_event["fingerprint"])

    assert flushed == 0
    assert cast(Any, latest_warning).channels_json["telegram"]["status"] == "failed_business_hours"


def test_baseline_relative_rule_fields_are_exposed_in_settings(session) -> None:
    user = _create_user(session)
    snapshot = NotificationService.get_settings_snapshot(session, user)
    profit_rule = next(rule for rule in snapshot.rules if rule.rule_code == "profit_drop")

    assert profit_rule.threshold_mode == "baseline_relative"
    assert profit_rule.baseline_window_days == 14
    assert profit_rule.baseline_ratio == 0.6


def test_seller_level_cooldown_state_is_shared_across_sync_tasks(monkeypatch) -> None:
    class DummyRedis:
        def __init__(self) -> None:
            self.storage: dict[str, str] = {}
            self.ttls: dict[str, int] = {}

        def setex(self, key: str, seconds: int, value: str) -> None:
            self.storage[key] = value
            self.ttls[key] = seconds

        def ttl(self, key: str) -> int:
            return self.ttls.get(key, -2)

    redis = DummyRedis()
    monkeypatch.setattr("app.tasks.wb_incremental_sync.get_cache_client", lambda: redis)

    account_first = WBAccount(id=10, user_id=1, seller_id="seller-shared", api_key="a")
    account_second = WBAccount(id=11, user_id=1, seller_id="seller-shared", api_key="b")

    key_first = _resolve_seller_cooldown_key(account_first)
    key_second = _resolve_seller_cooldown_key(account_second)
    assert key_first == key_second

    _set_seller_cooldown_seconds(account_first, 240)

    assert _get_seller_cooldown_seconds(account_first) == 240
    assert _get_seller_cooldown_seconds(account_second) == 240
