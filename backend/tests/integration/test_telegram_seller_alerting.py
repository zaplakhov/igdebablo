from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.notification import Notification, NotificationLog
from app.models.sales_data import SalesData
from app.models.telegram_binding import TelegramBindingCode
from app.models.user import User, UserGroup
from app.models.wb_account import WBAccount
from app.services.alert_service import AlertService
from app.services.notification_service import NotificationService
from app.services.telegram_binding_service import TelegramService as TelegramBindingService
from app.utils.auth import get_password_hash


@pytest.fixture()
def session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'telegram-seller-alerting.db'}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    Notification.__table__.create(bind=engine, checkfirst=True)
    NotificationLog.__table__.create(bind=engine, checkfirst=True)
    TelegramBindingCode.__table__.create(bind=engine, checkfirst=True)
    WBAccount.__table__.create(bind=engine, checkfirst=True)
    SalesData.__table__.create(bind=engine, checkfirst=True)
    db = session_local()
    try:
        yield db
    finally:
        db.close()


@pytest.mark.asyncio
async def test_binding_to_inbox_to_digest_flow(session) -> None:
    user = User(email="integration@example.com", password_hash=get_password_hash("test-password-123"), is_active=True, user_group=UserGroup.FREE, onboarding_completed=True)
    session.add(user)
    session.commit()
    session.refresh(user)

    code_payload = TelegramBindingService.generate_binding_code(session, user.id)
    bind_result = TelegramBindingService.bind_telegram(session, code_payload["code"], "999001")
    assert bind_result["telegram_id"] == "999001"

    settings = NotificationService.get_settings_snapshot(session, user)
    assert settings.channel.telegram_connected is True

    account = WBAccount(user_id=user.id, api_key="key", seller_id="seller", is_active=True)
    session.add(account)
    session.commit()
    session.refresh(account)
    for _ in range(3):
        session.add(SalesData(user_id=user.id, wb_account_id=account.id, nm_id="SKU-1", sku="SKU-1", sale_dt=date.today(), price=100, quantity=1, commission=20, logistics=10, advertising=90, cost_price=120, profit=-70, roi=-20, operation_type="sale"))
    session.commit()

    results = await AlertService.check_thresholds(session, user.id)
    assert len(results) >= 1
    unread = NotificationService.get_unread_summary(session, user.id)
    assert unread.unread_total >= 1
    history = NotificationService.get_history(session, user.id, limit=20)
    assert any(item.rule_code == "critical_net_loss" for item in history)

    marked = NotificationService.mark_all_read(session, user.id)
    assert marked.affected >= 1
    cleared = NotificationService.clear_history(session, user.id)
    assert cleared.affected >= 1

    session.add(NotificationLog(user_id=user.id, type="sku_bleeding", rule_code="sku_bleeding", severity="warning", state="open", title="SKU стабильно убыточен", message="SKU-2 продолжает терять деньги", summary="SKU-2 продолжает терять деньги", fingerprint="sku_bleeding:sku:SKU-2:rolling_7d", delivery_mode="digest", scope_type="sku", scope_key="SKU-2", scope_label="SKU-2"))
    session.commit()
    digest = await NotificationService.send_pending_digest(session, user)
    assert digest is not None
    assert digest.rule_code == "daily_digest"
