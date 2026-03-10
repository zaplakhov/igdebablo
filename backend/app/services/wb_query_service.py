"""
Сервис для запросов данных о продажах Wildberries
"""
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date
from typing import List, Optional, Dict, Any
from decimal import Decimal

from app.models.sales_data import SalesData
from app.utils.wb_parser import calculate_unit_economics
import logging

logger = logging.getLogger(__name__)


class WBQueryService:
    """Сервис для запросов данных о продажах"""

    @staticmethod
    def get_dashboard_segmentation_metadata(
        db: Session,
        user_id: int,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        wb_account_id: Optional[int] = None,
        requested_segment: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Возвращает честные метаданные о поддержке сегментации dashboard."""
        query = db.query(SalesData.delivery_type).filter(SalesData.user_id == user_id)

        if date_from:
            query = query.filter(SalesData.sale_dt >= date_from)
        if date_to:
            query = query.filter(SalesData.sale_dt <= date_to)
        if wb_account_id:
            query = query.filter(SalesData.wb_account_id == wb_account_id)

        segment_rows = (
            query.filter(SalesData.delivery_type.isnot(None))
            .distinct()
            .order_by(SalesData.delivery_type.asc())
            .all()
        )

        available_segments = [
            {
                "code": segment_code,
                "label": segment_code,
                "confidence": "inferred",
            }
            for (segment_code,) in segment_rows
            if segment_code
        ]

        unsupported_kpis = ["ordered", "ordered_quantity"]
        has_segments = len(available_segments) > 0

        if has_segments:
            message = (
                "Сегментация по delivery_type пока доступна только как дополнительный аналитический срез "
                "для продаж. Заказные KPI не поддерживают этот фильтр, поэтому dashboard остается "
                "в агрегированном режиме по всем схемам."
            )
        else:
            message = (
                "Для выбранного периода пока нет доступных сегментов исполнения. Dashboard показывает "
                "агрегированные данные по всем схемам."
            )

        return {
            "dimension_key": "delivery_type",
            "dimension_label": "Сегмент исполнения",
            "supports_global_segment_filter": False,
            "support_level": "partial" if has_segments else "unavailable",
            "available_segments": available_segments,
            "unsupported_kpis": unsupported_kpis,
            "requested_segment": requested_segment,
            "applied_segment": None,
            "message": message,
        }

    @staticmethod
    def get_sales_data(
        db: Session,
        user_id: int,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        category: Optional[str] = None,
        sku: Optional[str] = None,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> List[SalesData]:
        """
        Получение данных о продажах с фильтрами

        Args:
            db: Сессия БД
            user_id: ID пользователя
            date_from: Дата начала (опционально)
            date_to: Дата окончания (опционально)
            category: Категория (опционально)
            sku: SKU (опционально)
            wb_account_id: ID аккаунта WB (опционально)
            delivery_type: Эвристический сегмент исполнения (опционально)

        Returns:
            Список данных о продажах
        """
        query = db.query(SalesData).filter(SalesData.user_id == user_id)

        if date_from:
            query = query.filter(SalesData.sale_dt >= date_from)
        if date_to:
            query = query.filter(SalesData.sale_dt <= date_to)
        if category:
            query = query.filter(SalesData.category == category)
        if sku:
            query = query.filter(SalesData.sku == sku)
        if wb_account_id:
            query = query.filter(SalesData.wb_account_id == wb_account_id)
        if delivery_type:
            query = query.filter(SalesData.delivery_type == delivery_type)

        # Логирование для диагностики
        import sys
        sys.stderr.write(f"[GET_SALES_DEBUG] Fetching sales for user_id={user_id}, from={date_from}, to={date_to}\n")

        result = query.order_by(SalesData.sale_dt.desc()).all()
        sys.stderr.write(f"[GET_SALES_DEBUG] Found {len(result)} records\n")

        if len(result) > 0:
            sys.stderr.write(f"[GET_SALES_DEBUG] First record: {result[0].sku} - {result[0].price}\n")
        sys.stderr.flush()

        # Проверяем, есть ли данные в БД для этого пользователя и аккаунта
        total_count = db.query(SalesData).filter(SalesData.user_id == user_id).count()
        if wb_account_id:
            account_count = db.query(SalesData).filter(
                SalesData.user_id == user_id,
                SalesData.wb_account_id == wb_account_id
            ).count()
        else:
            account_count = total_count

        # Проверяем диапазон дат в БД
        if total_count > 0:
            min_date = db.query(func.min(SalesData.sale_dt)).filter(
                SalesData.user_id == user_id
            ).scalar()
            max_date = db.query(func.max(SalesData.sale_dt)).filter(
                SalesData.user_id == user_id
            ).scalar()
            logger.info(f"WB get_sales_data: Запрос для периода {date_from} - {date_to}, "
                       f"найдено {len(result)} записей. "
                       f"Всего в БД: {total_count} записей (для аккаунта: {account_count}), "
                       f"диапазон дат в БД: {min_date} - {max_date}")
        else:
            logger.warning(f"WB get_sales_data: В БД нет данных для пользователя {user_id}")

        return result

    @staticmethod
    def get_unit_economics(
        db: Session,
        user_id: int,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        group_by: str = "sku",  # "sku" или "category"
        category: Optional[str] = None,
        sku: Optional[str] = None,
    ) -> List[Dict]:
        """
        Получение unit economics данных

        Args:
            db: Сессия БД
            user_id: ID пользователя
            date_from: Дата начала (опционально)
            date_to: Дата окончания (опционально)
            group_by: Группировка ("sku" или "category")
            category: Фильтр по категории (опционально)
            sku: Фильтр по SKU (опционально)

        Returns:
            Список агрегированных данных
        """
        sales_data = WBQueryService.get_sales_data(
            db, user_id, date_from, date_to, category, sku
        )

        # Группируем данные
        grouped = {}
        for sale in sales_data:
            key = getattr(sale, group_by) or "unknown"

            if group_by == "sku":
                # Для SKU сохраняем больше метаданных
                key = (sale.sku, sale.category, sale.nm_id)

            if key not in grouped:
                grouped[key] = []

            # Собираем данные для расчета экономики
            sale_dict = {
                "price": sale.price,
                "quantity": sale.quantity,
                "cost_price": sale.cost_price or Decimal(0),
                "commission": sale.commission or Decimal(0),
                "logistics": sale.logistics or Decimal(0),
                "storage_fee": sale.storage_fee or Decimal(0),
                "penalty": sale.penalty or Decimal(0),
                "acquiring_fee": sale.acquiring_fee or Decimal(0),
                "advertising": sale.advertising or Decimal(0),
                "profit": sale.profit or Decimal(0),
                "cashback_commission_change": sale.cashback_commission_change or Decimal(0)
            }
            grouped[key].append(sale_dict)

        # Рассчитываем показатели для каждой группы
        result = []
        for key, items in grouped.items():
            economics = calculate_unit_economics(items)

            if group_by == "sku":
                sku_val, cat_val, nm_id_val = key
                result.append({
                    "sku": sku_val,
                    "category": cat_val,
                    "nm_id": nm_id_val,
                    **economics
                })
            else:
                result.append({
                    "category": key,
                    **economics
                })

        return result
