"""
Сервис для работы с подписками
"""
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from app.models.subscription import Subscription, SubscriptionPlan, SubscriptionStatus
from app.models.user import User, UserGroup


class SubscriptionService:
    """Сервис для управления подписками"""

    @staticmethod
    def get_user_subscription(db: Session, user_id: int) -> Subscription:
        """Получение текущей подписки пользователя"""
        subscription = db.query(Subscription).filter(
            Subscription.user_id == user_id,
            Subscription.status == SubscriptionStatus.ACTIVE
        ).order_by(Subscription.created_at.desc()).first()

        if not subscription:
            # Создаем бесплатную подписку по умолчанию
            subscription = Subscription(
                user_id=user_id,
                plan=SubscriptionPlan.FREE,
                status=SubscriptionStatus.ACTIVE
            )
            db.add(subscription)
            db.commit()
            db.refresh(subscription)

        return subscription

    @staticmethod
    def check_subscription_access(
        db: Session,
        user_id: int,
        required_plan: SubscriptionPlan = SubscriptionPlan.BASIC
    ) -> bool:
        """
        Проверка доступа пользователя к функциям подписки
        
        Args:
            db: Сессия БД
            user_id: ID пользователя
            required_plan: Требуемый план подписки
            
        Returns:
            True если доступ разрешен
        """
        subscription = SubscriptionService.get_user_subscription(db, user_id)

        # Проверяем срок действия
        if subscription.expires_at and subscription.expires_at < datetime.utcnow():
            subscription.status = SubscriptionStatus.EXPIRED
            db.commit()
            return False

        # Проверяем план
        plan_hierarchy = {
            SubscriptionPlan.FREE: 0,
            SubscriptionPlan.BASIC: 1,
            SubscriptionPlan.PRO: 2
        }

        user_plan_level = plan_hierarchy.get(subscription.plan, 0)
        required_plan_level = plan_hierarchy.get(required_plan, 0)

        return user_plan_level >= required_plan_level and subscription.status == SubscriptionStatus.ACTIVE

    @staticmethod
    def upgrade_subscription(
        db: Session,
        user_id: int,
        new_plan: SubscriptionPlan,
        duration_days: int = 30
    ) -> Subscription:
        """
        Обновление подписки пользователя
        
        Args:
            db: Сессия БД
            user_id: ID пользователя
            new_plan: Новый план подписки
            duration_days: Длительность подписки в днях
            
        Returns:
            Обновленная подписка
        """
        # Закрываем старую активную подписку
        old_subscription = db.query(Subscription).filter(
            Subscription.user_id == user_id,
            Subscription.status == SubscriptionStatus.ACTIVE
        ).first()

        if old_subscription:
            old_subscription.status = SubscriptionStatus.CANCELLED
            db.commit()

        # Создаем новую подписку
        new_subscription = Subscription(
            user_id=user_id,
            plan=new_plan,
            status=SubscriptionStatus.ACTIVE,
            expires_at=datetime.utcnow() + timedelta(days=duration_days)
        )
        db.add(new_subscription)
        db.commit()
        db.refresh(new_subscription)

        return new_subscription

    @staticmethod
    def sync_group_with_subscription(db: Session, user: User, user_group: UserGroup) -> None:
        """Согласует coarse-grained группу с состоянием подписки."""
        if user_group not in {UserGroup.FREE, UserGroup.SUBSCRIPTION}:
            return

        subscription = SubscriptionService.get_user_subscription(db, user.id)

        if user_group == UserGroup.FREE:
            subscription.plan = SubscriptionPlan.FREE
            subscription.status = SubscriptionStatus.ACTIVE
            subscription.expires_at = None
        else:
            if subscription.plan == SubscriptionPlan.FREE:
                subscription.plan = SubscriptionPlan.BASIC
            subscription.status = SubscriptionStatus.ACTIVE

        db.commit()
        db.refresh(subscription)
