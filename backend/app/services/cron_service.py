"""
Сервис для фоновых задач (cron jobs)
"""
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.wb_account import WBAccount
from app.models.user import User
from app.services.sync_service import SyncService
from app.services.alert_service import AlertService
from app.services.notification_service import NotificationService
from datetime import datetime, timedelta
import logging
from typing import Any, cast

logger = logging.getLogger(__name__)


class CronService:
    """Сервис для выполнения фоновых задач"""

    @staticmethod
    async def sync_all_accounts():
        """Синхронизация данных для всех активных аккаунтов WB"""
        db = SessionLocal()
        try:
            active_accounts = db.query(WBAccount).filter(
                WBAccount.is_active == True
            ).all()

            logger.info(f"Начинаем синхронизацию для {len(active_accounts)} аккаунтов")

            for account in active_accounts:
                try:
                    # Синхронизируем данные за последние 7 дней
                    date_from = (datetime.now() - timedelta(days=7)).date().isoformat()
                    date_to = datetime.now().date().isoformat()

                    synced_count = await SyncService.sync_sales_data(
                        db=db,
                        wb_account=account,
                        date_from=date_from,
                        date_to=date_to
                    )

                    logger.info(
                        f"Аккаунт {account.id}: синхронизировано {synced_count} записей"
                    )
                except Exception as e:
                    logger.error(f"Ошибка синхронизации аккаунта {account.id}: {e}")

        finally:
            db.close()

    @staticmethod
    async def check_all_alerts():
        """Проверка пороговых значений для всех пользователей"""
        db = SessionLocal()
        try:
            users_with_notifications = db.query(User).join(
                User.notifications
            ).filter(
                User.is_active == True
            ).all()

            logger.info(f"Проверка алертов для {len(users_with_notifications)} пользователей")

            for user in users_with_notifications:
                try:
                    alerts = await AlertService.check_thresholds(db, cast(int, cast(Any, user).id))
                    if alerts:
                        logger.info(
                            f"Пользователь {user.id}: отправлено {len(alerts)} алертов"
                        )
                except Exception as e:
                    logger.error(f"Ошибка проверки алертов для пользователя {user.id}: {e}")

        finally:
            db.close()

    @staticmethod
    async def send_notification_digests():
        """Отправка накопленных seller-safety digest-сводок."""
        db = SessionLocal()
        try:
            users_with_notifications = db.query(User).join(User.notifications).filter(User.is_active == True).all()
            logger.info(f"Формирование digest для {len(users_with_notifications)} пользователей")
            for user in users_with_notifications:
                try:
                    result = await NotificationService.send_pending_digest(db, user, ignore_schedule=False)
                    if result:
                        logger.info("Пользователь %s: digest отправлен", user.id)
                except Exception as e:
                    logger.error(f"Ошибка отправки digest для пользователя {user.id}: {e}")
        finally:
            db.close()

    @staticmethod
    async def run_seller_safety_fast_pass(user_id: int | None = None, wb_account_id: int | None = None) -> dict[str, int]:
        """Запускает fast-pass evaluation для одного пользователя или для всех активных."""
        db = SessionLocal()
        try:
            query = db.query(User).filter(User.is_active == True)
            if user_id is not None:
                query = query.filter(User.id == user_id)
            else:
                query = query.join(WBAccount, WBAccount.user_id == User.id).filter(WBAccount.is_active == True).distinct()

            users = query.all()
            total_alerts = 0
            for user in users:
                try:
                    alerts = await AlertService.check_thresholds(db, cast(int, cast(Any, user).id), wb_account_id=wb_account_id)
                    await NotificationService.flush_pending_business_hours(db, user)
                    total_alerts += len(alerts)
                except Exception as e:
                    logger.error("Ошибка seller-safety fast pass для пользователя %s: %s", user.id, e)

            return {"users": len(users), "alerts": total_alerts}
        finally:
            db.close()

    @staticmethod
    async def run_seller_safety_daily_digest(user_id: int | None = None) -> dict[str, int]:
        """Запускает daily digest для одного пользователя или для всех активных."""
        db = SessionLocal()
        try:
            query = db.query(User).filter(User.is_active == True)
            if user_id is not None:
                query = query.filter(User.id == user_id)
            else:
                query = query.join(WBAccount, WBAccount.user_id == User.id).filter(WBAccount.is_active == True).distinct()

            users = query.all()
            sent = 0
            for user in users:
                try:
                    result = await NotificationService.send_pending_digest(db, user, ignore_schedule=False)
                    if result:
                        sent += 1
                except Exception as e:
                    logger.error("Ошибка seller-safety digest для пользователя %s: %s", user.id, e)

            return {"users": len(users), "digests": sent}
        finally:
            db.close()

    @staticmethod
    async def update_subscription_statuses():
        """Обновление статусов подписок (проверка истечения)"""
        db = SessionLocal()
        try:
            from app.models.subscription import Subscription, SubscriptionStatus
            from datetime import datetime

            expired_subscriptions = db.query(Subscription).filter(
                Subscription.status == SubscriptionStatus.ACTIVE,
                Subscription.expires_at < datetime.utcnow()
            ).all()

            for subscription in expired_subscriptions:
                cast(Any, subscription).status = SubscriptionStatus.EXPIRED
                logger.info(f"Подписка {subscription.id} истекла")

            db.commit()
            logger.info(f"Обновлено {len(expired_subscriptions)} подписок")

        finally:
            db.close()
