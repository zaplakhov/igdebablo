"""
Сервис для запросов данных о продажах Wildberries
"""
from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional, Dict, Any

from app.models.sales_data import SalesData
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

        result = query.order_by(SalesData.sale_dt.desc()).all()
        logger.debug(
            "WB get_sales_data: найдено %s записей для user_id=%s, период %s - %s",
            len(result),
            user_id,
            date_from,
            date_to,
        )

        return result
