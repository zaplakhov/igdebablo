"""
Сервис для работы со справочником комиссий Wildberries
"""
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from decimal import Decimal
from typing import Optional, Dict, List
from datetime import datetime, date
from app.models.wb_commission import WBCommission
from app.models.sales_data import SalesData


class CommissionService:
    """Сервис для работы со справочником комиссий"""

    @staticmethod
    def get_commission_by_category(
        db: Session,
        category_name: str,
        effective_date: Optional[date] = None
    ) -> Optional[WBCommission]:
        """
        Получить комиссию по категории
        
        Args:
            db: Сессия БД
            category_name: Название категории
            effective_date: Дата, на которую нужна комиссия (по умолчанию - сегодня)
            
        Returns:
            WBCommission или None
        """
        if effective_date is None:
            effective_date = date.today()
        
        effective_datetime = datetime.combine(effective_date, datetime.min.time())
        
        # Ищем активную комиссию для категории
        # Сначала пробуем найти с учетом дат
        query = db.query(WBCommission).filter(
            WBCommission.category_name == category_name,
            WBCommission.is_active == True
        )
        
        # Фильтруем по дате действия, если указана
        query_with_dates = query.filter(
            or_(
                WBCommission.effective_from.is_(None),
                WBCommission.effective_from <= effective_datetime
            ),
            or_(
                WBCommission.effective_to.is_(None),
                WBCommission.effective_to >= effective_datetime
            )
        )
        
        # Сортируем по дате начала действия (берем самую актуальную)
        commission = query_with_dates.order_by(
            WBCommission.effective_from.desc().nullslast()
        ).first()
        
        # Если не нашли с учетом дат, ищем любую активную комиссию для категории
        if not commission:
            commission = db.query(WBCommission).filter(
                WBCommission.category_name == category_name,
                WBCommission.is_active == True
            ).order_by(
                WBCommission.effective_from.desc().nullslast(),
                WBCommission.created_at.desc()
            ).first()
        
        return commission

    @staticmethod
    def calculate_commission_from_price(
        price: Decimal,
        commission_rate: Decimal
    ) -> Decimal:
        """
        Рассчитать комиссию в рублях на основе цены и процента
        
        Args:
            price: Цена товара
            commission_rate: Процент комиссии
            
        Returns:
            Комиссия в рублях
        """
        return (price * commission_rate) / Decimal(100)

    @staticmethod
    def get_or_calculate_commission(
        db: Session,
        category_name: Optional[str],
        price: Decimal,
        commission_from_api: Optional[Decimal] = None
    ) -> Decimal:
        """
        Получить комиссию из API или рассчитать по справочнику
        
        Args:
            db: Сессия БД
            category_name: Название категории
            price: Цена товара
            commission_from_api: Комиссия из API (если есть)
            
        Returns:
            Комиссия в рублях
        """
        # Если комиссия пришла из API, используем её
        if commission_from_api is not None and commission_from_api > 0:
            return commission_from_api
        
        # Если нет категории, возвращаем 0
        if not category_name:
            return Decimal(0)
        
        # Пытаемся найти комиссию в справочнике
        commission = CommissionService.get_commission_by_category(db, category_name)
        
        if commission:
            calculated = CommissionService.calculate_commission_from_price(
                price, commission.commission_rate
            )
            # Применяем ограничения min/max, если они есть
            if commission.min_commission and calculated < commission.min_commission:
                return commission.min_commission
            if commission.max_commission and calculated > commission.max_commission:
                return commission.max_commission
            return calculated
        
        # Если не нашли в справочнике, возвращаем 0
        return Decimal(0)

    @staticmethod
    def build_commission_dictionary_from_sales(
        db: Session,
        min_sales_count: int = 10
    ) -> Dict[str, Dict]:
        """
        Построить справочник комиссий на основе исторических данных продаж
        
        Анализирует продажи и вычисляет средний процент комиссии по категориям
        
        Args:
            db: Сессия БД
            min_sales_count: Минимальное количество продаж для категории, чтобы включить её в справочник
            
        Returns:
            Словарь {category_name: {rate: Decimal, count: int}}
        """
        # Получаем все продажи с комиссиями и категориями
        sales = db.query(SalesData).filter(
            SalesData.category.isnot(None),
            SalesData.commission > 0,
            SalesData.price > 0
        ).all()
        
        # Группируем по категориям
        category_stats = {}
        
        for sale in sales:
            category = sale.category
            if not category:
                continue
            
            if category not in category_stats:
                category_stats[category] = {
                    'total_commission': Decimal(0),
                    'total_price': Decimal(0),
                    'count': 0
                }
            
            category_stats[category]['total_commission'] += sale.commission
            category_stats[category]['total_price'] += sale.price * sale.quantity
            category_stats[category]['count'] += sale.quantity
        
        # Вычисляем средний процент комиссии для каждой категории
        result = {}
        for category, stats in category_stats.items():
            if stats['count'] >= min_sales_count and stats['total_price'] > 0:
                avg_rate = (stats['total_commission'] / stats['total_price']) * Decimal(100)
                result[category] = {
                    'rate': avg_rate,
                    'count': stats['count']
                }
        
        return result

    @staticmethod
    def sync_commissions_from_sales(
        db: Session,
        min_sales_count: int = 10,
        effective_from: Optional[datetime] = None
    ) -> int:
        """
        Синхронизировать справочник комиссий из исторических данных продаж
        
        Args:
            db: Сессия БД
            min_sales_count: Минимальное количество продаж для категории
            effective_from: Дата начала действия новых комиссий (по умолчанию - сегодня)
            
        Returns:
            Количество обновленных/созданных записей
        """
        if effective_from is None:
            effective_from = datetime.utcnow()
        
        dictionary = CommissionService.build_commission_dictionary_from_sales(
            db, min_sales_count
        )
        
        updated_count = 0
        
        for category_name, stats in dictionary.items():
            # Проверяем, есть ли уже активная комиссия для этой категории
            existing = db.query(WBCommission).filter(
                WBCommission.category_name == category_name,
                WBCommission.is_active == True,
                or_(
                    WBCommission.effective_from.is_(None),
                    WBCommission.effective_from <= effective_from
                ),
                or_(
                    WBCommission.effective_to.is_(None),
                    WBCommission.effective_to >= effective_from
                )
            ).first()
            
            if existing:
                # Обновляем существующую запись
                existing.commission_rate = stats['rate']
                existing.updated_at = datetime.utcnow()
                updated_count += 1
            else:
                # Создаем новую запись
                new_commission = WBCommission(
                    category_name=category_name,
                    commission_rate=stats['rate'],
                    is_active=True,
                    effective_from=effective_from,
                    notes=f"Автоматически создано на основе {stats['count']} продаж"
                )
                db.add(new_commission)
                updated_count += 1
        
        db.commit()
        return updated_count

    @staticmethod
    def get_all_commissions(
        db: Session,
        active_only: bool = True
    ) -> List[WBCommission]:
        """
        Получить все комиссии из справочника
        
        Args:
            db: Сессия БД
            active_only: Только активные комиссии
            
        Returns:
            Список комиссий
        """
        query = db.query(WBCommission)
        
        if active_only:
            query = query.filter(WBCommission.is_active == True)
        
        return query.order_by(WBCommission.category_name).all()

