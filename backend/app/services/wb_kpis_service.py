"""
Сервис для расчета KPI Wildberries
"""
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date, datetime
from typing import Dict, Optional, List
from decimal import Decimal

from app.models.sales_data import SalesData
from app.models.order_data import OrderData
from app.models.kpi_thresholds import KPIThresholds
from app.repositories.wb_repository import WBRepository
from app.services.dashboard_kpi_facade import DashboardKpiFacade
from app.services.metrics_service import MetricsService
from app.services.wb_query_service import WBQueryService
from app.utils.cache import get_cached_kpi, cache_kpi
import logging

logger = logging.getLogger(__name__)


class WBKPIsService:
    """Сервис для расчета KPI WB"""

    @staticmethod
    def _resolve_kpi_statuses(db: Session, user_id: int, kpis: Dict) -> Dict[str, str]:
        thresholds = db.query(KPIThresholds).filter(KPIThresholds.user_id == user_id).first()
        if thresholds is None:
            thresholds = KPIThresholds(user_id=user_id)
            db.add(thresholds)
            db.commit()
            db.refresh(thresholds)

        revenue = Decimal(str(kpis.get("revenue", 0) or 0))
        gross_profit = Decimal(str(kpis.get("gross_profit", 0) or 0))
        returns_percent = Decimal(str(kpis.get("returns_percent", 0) or 0))
        advertising = Decimal(str(kpis.get("advertising", 0) or 0))
        expenses_breakdown = kpis.get("expenses_breakdown", {}) or {}
        logistics_expense = Decimal(str(expenses_breakdown.get("logistics", 0) or 0))

        margin_percent = Decimal(0)
        drr_percent = Decimal(0)
        logistics_percent = Decimal(0)
        if revenue > 0:
            margin_percent = (gross_profit / revenue) * Decimal(100)
            drr_percent = (advertising / revenue) * Decimal(100)
            logistics_percent = (logistics_expense / revenue) * Decimal(100)

        def classify_desc(value: Decimal, warn: Decimal, critical: Decimal) -> str:
            if value <= critical:
                return "critical"
            if value <= warn:
                return "warn"
            return "ok"

        def classify_asc(value: Decimal, warn: Decimal, critical: Decimal) -> str:
            if value >= critical:
                return "critical"
            if value >= warn:
                return "warn"
            return "ok"

        return {
            "margin": classify_desc(
                margin_percent,
                Decimal(str(thresholds.margin_warn)),
                Decimal(str(thresholds.margin_critical)),
            ),
            "drr": classify_asc(
                drr_percent,
                Decimal(str(thresholds.drr_warn)),
                Decimal(str(thresholds.drr_critical)),
            ),
            "returns": classify_asc(
                returns_percent,
                Decimal(str(thresholds.returns_warn)),
                Decimal(str(thresholds.returns_critical)),
            ),
            "logistics": classify_asc(
                logistics_percent,
                Decimal(str(thresholds.logistics_warn)),
                Decimal(str(thresholds.logistics_critical)),
            ),
        }

    @staticmethod
    def get_dashboard_kpis_v2(
        db: Session,
        user_id: int,
        date_from: date,
        date_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> Dict:
        """
        Получение KPI для дашборда с использованием MetricsService (v2)

        Рефакторинг старого метода с разделением ответственности:
        - Получение данных из БД (этот метод)
        - Расчёт метрик (MetricsService)
        - Кэширование (cache utils)

        Args:
            db: Сессия БД
            user_id: ID пользователя
            date_from: Дата начала
            date_to: Дата окончания
            wb_account_id: ID аккаунта WB (опционально)
            delivery_type: Тип доставки FBO или FBS (опционально)

        Returns:
            Словарь с KPI
        """
        logger.info(f"WB KPI v2: Запрос данных для периода {date_from} - {date_to}")

        # 1. Проверка кэша
        date_from_str = date_from.isoformat() if hasattr(date_from, 'isoformat') else str(date_from)
        date_to_str = date_to.isoformat() if hasattr(date_to, 'isoformat') else str(date_to)
        cached_kpi = get_cached_kpi(user_id, date_from_str, date_to_str, wb_account_id, delivery_type)
        if cached_kpi is not None:
            logger.info("WB KPI v2: Данные из кэша")
            for key, value in cached_kpi.items():
                if isinstance(value, str) and ('.' in value or value.isdigit()):
                    try:
                        cached_kpi[key] = Decimal(value)
                    except:
                        pass
            return cached_kpi

        segmentation_metadata = WBQueryService.get_dashboard_segmentation_metadata(
            db=db,
            user_id=user_id,
            date_from=date_from,
            date_to=date_to,
            wb_account_id=wb_account_id,
            requested_segment=delivery_type,
        )
        effective_delivery_type = None

        if delivery_type and not segmentation_metadata["supports_global_segment_filter"]:
            logger.info(
                "WB KPI v2: delivery_type=%s проигнорирован, потому что глобальная сегментация dashboard не поддерживается",
                delivery_type,
            )

        # 2. Получение WB аккаунтов через репозиторий
        wb_accounts = WBRepository.get_accounts_for_user(db, user_id, wb_account_id)

        if not wb_accounts:
            logger.warning(f"WB KPI v2: У пользователя {user_id} нет WB аккаунтов")
            return {
                "sales": Decimal(0),
                "revenue": Decimal(0),
                "cost": Decimal(0),
                "expenses": Decimal(0),
                "gross_profit": Decimal(0),
                "returns": Decimal(0),
                "returns_percent": Decimal(0),
                "returns_quantity": 0,
                "advertising": Decimal(0),
                "ordered": Decimal(0),
                "ordered_quantity": 0,
                "kpi_statuses": {
                    "margin": "ok",
                    "drr": "ok",
                    "returns": "ok",
                    "logistics": "ok",
                },
                "segmentation": segmentation_metadata,
            }

        wb_account_ids = [acc.id for acc in wb_accounts]

        # 3. Получение данных о продажах
        sales_query = db.query(SalesData).filter(
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to,
            SalesData.wb_account_id.in_(wb_account_ids)
        )
        if effective_delivery_type:
            sales_query = sales_query.filter(SalesData.delivery_type == effective_delivery_type)
        sales_query = DashboardKpiFacade.apply_canonical_pnl_filter(
            db,
            sales_query,
            account_ids=wb_account_ids,
            period_from=date_from,
            period_to=date_to,
        )

        sales_data = sales_query.all()
        logger.info(f"WB KPI v2: Получено {len(sales_data)} записей продаж")

        # 3.1 Получение данных о заказах
        orders_query = db.query(OrderData).filter(
            OrderData.date >= datetime.combine(date_from, datetime.min.time()),
            OrderData.date <= datetime.combine(date_to, datetime.max.time()),
            OrderData.wb_account_id.in_(wb_account_ids)
        )
        orders_data = orders_query.all()
        logger.info(f"WB KPI v2: Получено {len(orders_data)} записей заказов")

        # 4. Получение расходов на рекламу
        from app.models.wb_advert_stats import WBAdvertStats
        advertising_total = db.query(
            func.sum(WBAdvertStats.spend)
        ).filter(
            WBAdvertStats.user_id == user_id,
            WBAdvertStats.wb_account_id.in_(wb_account_ids),
            WBAdvertStats.date >= date_from,
            WBAdvertStats.date <= date_to
        ).scalar() or Decimal(0)

        # 5. Расчёт метрик через MetricsService
        kpis = MetricsService.calculate_all_kpis(
            sales_data=sales_data,
            orders_data=orders_data,
            advertising_total=advertising_total
        )

        # 6. Формирование результата (для обратной совместимости)
        result = {
            "ordered": kpis["ordered"],
            "ordered_quantity": kpis["ordered_quantity"],
            "sales": kpis["sales"],
            "revenue": kpis["revenue"],
            "cost": kpis["cost"],
            "expenses": kpis["expenses"],
            "gross_profit": kpis["gross_profit"],
            "returns": kpis["returns"],
            "returns_percent": kpis["returns_percent"],
            "returns_quantity": kpis["returns_quantity"],
            "advertising": kpis["advertising"],
            "kpi_statuses": WBKPIsService._resolve_kpi_statuses(db, user_id, kpis),
            "segmentation": {
                **segmentation_metadata,
                "applied_segment": effective_delivery_type,
            },
        }

        # 7. Сохранение в кэш
        cache_data = {k: str(v) if isinstance(v, Decimal) else v for k, v in result.items()}
        cache_kpi(user_id, date_from_str, date_to_str, wb_account_id, delivery_type, cache_data, ttl=600)

        logger.info(f"WB KPI v2: revenue={result['revenue']}, expenses={result['expenses']}, profit={result['gross_profit']}")

        return result

    @staticmethod
    def get_dashboard_kpis(
        db: Session,
        user_id: int,
        date_from: date,
        date_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> Dict:
        """
        Получение KPI для дашборда с кэшированием (теперь через v2/MetricsService)
        """
        return WBKPIsService.get_dashboard_kpis_v2(
            db, user_id, date_from, date_to, wb_account_id, delivery_type
        )
