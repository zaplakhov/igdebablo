"""
Сервис для фоновых задач (cron jobs)
"""
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.wb_account import WBAccount
from app.models.user import User
from app.services.sync_service import SyncService
from app.services.alert_service import AlertService
from datetime import datetime, timedelta
import logging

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
                    alerts = await AlertService.check_thresholds(db, user.id)
                    if alerts:
                        logger.info(
                            f"Пользователь {user.id}: отправлено {len(alerts)} алертов"
                        )
                except Exception as e:
                    logger.error(f"Ошибка проверки алертов для пользователя {user.id}: {e}")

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
                subscription.status = SubscriptionStatus.EXPIRED
                logger.info(f"Подписка {subscription.id} истекла")

            db.commit()
            logger.info(f"Обновлено {len(expired_subscriptions)} подписок")

        finally:
            db.close()

