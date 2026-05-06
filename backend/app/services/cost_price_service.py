"""
Сервис для работы с себестоимостью товаров
"""
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from decimal import Decimal
import logging

from app.models.cost_price import CostPrice
from app.models.sales_data import SalesData

logger = logging.getLogger(__name__)


class CostPriceService:
    """Сервис для управления себестоимостью"""

    @staticmethod
    def get_cost_price(db: Session, user_id: int, sku: str) -> Optional[CostPrice]:
        """
        Получение себестоимости по SKU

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
    def get_all_cost_prices(db: Session, user_id: int) -> List[CostPrice]:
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
    def get_last_upload_date(db: Session, user_id: int) -> Optional[dict]:
        """
        Получение даты последней загрузки себестоимости

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            Словарь с датой или None
        """
        last_upload = db.query(func.max(CostPrice.updated_at)).filter(
            CostPrice.user_id == user_id
        ).scalar()

        if last_upload:
            return {
                "last_upload": last_upload.isoformat(),
                "has_data": True
            }
        else:
            return {
                "last_upload": None,
                "has_data": False
            }

    @staticmethod
    def create_or_update_cost_price(
        db: Session,
        user_id: int,
        sku: str,
        cost_price: Decimal
    ) -> CostPrice:
        """
        Создание или обновление себестоимости

        Args:
            db: Сессия БД
            user_id: ID пользователя
            sku: SKU товара
            cost_price: Себестоимость

        Returns:
            Объект себестоимости
        """
        existing = CostPriceService.get_cost_price(db, user_id, sku)

        if existing:
            existing.cost_price = cost_price
            # Обновляем существующие продажи с новой себестоимостью
            CostPriceService._update_sales_data_with_cost_price(
                db, user_id, sku, cost_price
            )
            db.commit()
            db.refresh(existing)
            return existing
        else:
            new_cost_price = CostPrice(
                user_id=user_id,
                sku=sku,
                cost_price=cost_price
            )
            db.add(new_cost_price)
            db.commit()
            db.refresh(new_cost_price)
            return new_cost_price

    @staticmethod
    def delete_cost_price(db: Session, user_id: int, sku: str) -> bool:
        """
        Удаление себестоимости

        Args:
            db: Сессия БД
            user_id: ID пользователя
            sku: SKU товара

        Returns:
            True если удалено, False если не найдено
        """
        cost_price = CostPriceService.get_cost_price(db, user_id, sku)

        if not cost_price:
            return False

        db.delete(cost_price)
        db.commit()
        return True

    @staticmethod
    def recalculate_all_sales(db: Session, user_id: int) -> dict:
        """
        Пересчет себестоимости для всех существующих продаж

        Args:
            db: Сессия БД
            user_id: ID пользователя

        Returns:
            Словарь с результатами пересчета
        """
        # Получаем все себестоимости пользователя
        cost_prices = CostPriceService.get_all_cost_prices(db, user_id)

        updated_count = 0

        for cp in cost_prices:
            count = CostPriceService._update_sales_data_with_cost_price(
                db, user_id, cp.sku, cp.cost_price
            )
            updated_count += count

        db.commit()

        return {
            "message": "Пересчет завершен",
            "updated_sales": updated_count,
            "cost_prices_processed": len(cost_prices)
        }

    @staticmethod
    def _update_sales_data_with_cost_price(
        db: Session,
        user_id: int,
        sku: str,
        cost_price: Decimal
    ) -> int:
        """
        Обновляет существующие записи о продажах с новой себестоимостью

        Args:
            db: Сессия БД
            user_id: ID пользователя
            sku: SKU товара (может быть nm_id или supplierArticle)
            cost_price: Новая себестоимость

        Returns:
            Количество обновленных записей
        """
        # Ищем продажи по nm_id (если sku - это nm_id) или по sku (если это supplierArticle)
        # Проверяем, является ли sku числом (nm_id)
        is_nm_id = False
        try:
            int(sku)
            is_nm_id = True
        except ValueError:
            pass

        if is_nm_id:
            # Ищем по nm_id
            sales_to_update = db.query(SalesData).filter(
                SalesData.user_id == user_id,
                SalesData.nm_id == sku
            ).all()
        else:
            # Ищем по sku (supplierArticle)
            sales_to_update = db.query(SalesData).filter(
                SalesData.user_id == user_id,
                SalesData.sku == sku
            ).all()

        # Обновляем каждую запись о продаже
        updated_count = 0
        for sale in sales_to_update:
            sale.cost_price = cost_price
            # Пересчитываем прибыль, ROI и маржу
            if cost_price:
                quantity = abs(sale.quantity)
                total_cost = cost_price * quantity
                total_revenue = sale.price * quantity
                total_expenses = (
                    sale.commission +
                    sale.logistics +
                    (sale.storage_fee or 0) +
                    abs(sale.penalty or 0) +
                    abs(getattr(sale, "deduction", 0) or 0) -
                    (getattr(sale, "additional_payment", 0) or 0) +
                    (sale.acquiring_fee or 0) +
                    (sale.advertising or 0)
                )
                profit = total_revenue - total_cost - total_expenses
                sale.profit = profit
                if total_cost > 0:
                    sale.roi = (profit / total_cost) * 100
                if total_revenue > 0:
                    sale.margin = (profit / total_revenue) * 100
                updated_count += 1
            else:
                sale.profit = None
                sale.roi = None
                sale.margin = None

        return updated_count

    @staticmethod
    def _is_nm_id(sku: str) -> bool:
        """
        Проверяет, является ли SKU числом (nm_id)

        Args:
            sku: SKU для проверки

        Returns:
            True если это nm_id, иначе False
        """
        try:
            int(sku)
            return True
        except ValueError:
            return False

    @staticmethod
    def _find_sales_by_sku(
        db: Session,
        user_id: int,
        sku: str,
        is_nm_id: bool
    ) -> List[SalesData]:
        """
        Находит продажи по SKU или nm_id

        Args:
            db: Сессия БД
            user_id: ID пользователя
            sku: SKU или nm_id
            is_nm_id: True если это nm_id

        Returns:
            Список продаж
        """
        if is_nm_id:
            return db.query(SalesData).filter(
                SalesData.user_id == user_id,
                SalesData.nm_id == sku
            ).all()
        else:
            return db.query(SalesData).filter(
                SalesData.user_id == user_id,
                SalesData.sku == sku
            ).all()

    @staticmethod
    def _recalculate_profit_metrics(sale: SalesData, cost_price: Decimal) -> None:
        """
        Пересчитывает финансовые метрики для продажи

        Args:
            sale: Объект продажи
            cost_price: Себестоимость
        """
        if cost_price:
            quantity = abs(sale.quantity)
            total_cost = cost_price * quantity
            total_revenue = sale.price * quantity
            total_expenses = (
                sale.commission +
                sale.logistics +
                (sale.storage_fee or 0) +
                abs(sale.penalty or 0) +
                abs(getattr(sale, "deduction", 0) or 0) -
                (getattr(sale, "additional_payment", 0) or 0) +
                (sale.acquiring_fee or 0) +
                (sale.advertising or 0)
            )
            profit = total_revenue - total_cost - total_expenses
            sale.profit = profit
            if total_cost > 0:
                sale.roi = (profit / total_cost) * 100
            if total_revenue > 0:
                sale.margin = (profit / total_revenue) * 100
        else:
            sale.profit = None
            sale.roi = None
            sale.margin = None
