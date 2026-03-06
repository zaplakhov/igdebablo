"""
Репозиторий для работы с себестоимостью (CostPrice)
"""
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from decimal import Decimal

from app.models.cost_price import CostPrice


class CostPriceRepository:
    """Репозиторий для CostPrice"""

    @staticmethod
    def get_by_user_and_sku(db: Session, user_id: int, sku: str) -> Optional[CostPrice]:
        """
        Получение себестоимости по пользователю и SKU

        Args:
            db: Сессия БД
            user_id: ID пользователя
            sku: SKU товара

        Returns:
            Объект себестоимости или None
        """
        return db.query(CostPrice).filter(
            CostPrice.user_id == user_id,
            CostPrice.sku == sku
        ).first()

    @staticmethod
    def get_all_by_user(db: Session, user_id: int) -> List[CostPrice]:
        """
        Получение всех себестоимостей пользователя

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            Список себестоимостей
        """
        return db.query(CostPrice).filter(
            CostPrice.user_id == user_id
        ).all()

    @staticmethod
    def get_last_update_date(db: Session, user_id: int) -> Optional[str]:
        """
        Получение даты последнего обновления себестоимости

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            ISO-строка даты или None
        """
        last_update = db.query(func.max(CostPrice.updated_at)).filter(
            CostPrice.user_id == user_id
        ).scalar()

        return last_update.isoformat() if last_update else None

    @staticmethod
    def create(db: Session, user_id: int, sku: str, cost_price: Decimal) -> CostPrice:
        """
        Создание новой себестоимости

        Args:
            db: Сессия БД
            user_id: ID пользователя
            sku: SKU товара
            cost_price: Себестоимость

        Returns:
            Созданный объект себестоимости
        """
        cost_price_obj = CostPrice(
            user_id=user_id,
            sku=sku,
            cost_price=cost_price
        )
        db.add(cost_price_obj)
        db.commit()
        db.refresh(cost_price_obj)
        return cost_price_obj

    @staticmethod
    def update(db: Session, cost_price_obj: CostPrice, new_cost_price: Decimal) -> CostPrice:
        """
        Обновление себестоимости

        Args:
            db: Сессия БД
            cost_price_obj: Объект себестоимости
            new_cost_price: Новая себестоимость

        Returns:
            Обновленный объект себестоимости
        """
        cost_price_obj.cost_price = new_cost_price
        db.commit()
        db.refresh(cost_price_obj)
        return cost_price_obj

    @staticmethod
    def delete(db: Session, user_id: int, sku: str) -> bool:
        """
        Удаление себестоимости

        Args:
            db: Сессия БД
            user_id: ID пользователя
            sku: SKU товара

        Returns:
            True если удалено, False если не найдено
        """
        cost_price = CostPriceRepository.get_by_user_and_sku(db, user_id, sku)
        if not cost_price:
            return False

        db.delete(cost_price)
        db.commit()
        return True

    @staticmethod
    def count_by_user(db: Session, user_id: int) -> int:
        """
        Подсчет количества себестоимостей пользователя

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            Количество записей
        """
        return db.query(CostPrice).filter(
            CostPrice.user_id == user_id
        ).count()
