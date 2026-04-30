"""
Сервис динамики продаж dashboard v2.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable, Literal, Optional

from sqlalchemy.orm import Session

from app.schemas.dashboard import (
    DashboardSalesDynamicsResponse,
    DashboardSalesDynamicsSeriesItem,
)
from app.services.dashboard_formulas_service import DashboardFormulasService
from app.services.dashboard_kpi_facade import DashboardKpiFacade


Bucket = Literal["day", "week", "month"]


class DashboardSalesDynamicsService:
    """Готовит точки графика только из backend SSOT-формул."""

    @classmethod
    def build_dynamics(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
        bucket: Bucket = "day",
    ) -> DashboardSalesDynamicsResponse:
        series: list[DashboardSalesDynamicsSeriesItem] = []

        for bucket_start, bucket_end, label in cls._iter_buckets(period_from, period_to, bucket):
            metrics_from = max(bucket_start, period_from)
            metrics_to = min(bucket_end, period_to)
            metrics = DashboardKpiFacade.calculate_period_metrics(
                db,
                user_id=user_id,
                period_from=metrics_from,
                period_to=metrics_to,
                wb_account_id=wb_account_id,
                delivery_type=delivery_type,
            )
            series.append(
                DashboardSalesDynamicsSeriesItem(
                    bucket_start=bucket_start.isoformat(),
                    label=label,
                    sales=DashboardFormulasService.to_string(metrics.sold) or "0",
                    revenue=DashboardFormulasService.to_string(metrics.revenue) or "0",
                    expenses=DashboardFormulasService.to_string(metrics.expenses) or "0",
                    cost=DashboardFormulasService.to_string(metrics.cost) or "0",
                    gross_profit=DashboardFormulasService.to_string(metrics.gross_profit) or "0",
                    returns=DashboardFormulasService.to_string(metrics.returns) or "0",
                )
            )

        return DashboardSalesDynamicsResponse(bucket=bucket, series=series)

    @classmethod
    def _iter_buckets(cls, period_from: date, period_to: date, bucket: Bucket) -> Iterable[tuple[date, date, str]]:
        if bucket == "day":
            current = period_from
            while current <= period_to:
                yield current, current, current.strftime("%d.%m")
                current += timedelta(days=1)
            return

        if bucket == "week":
            current = period_from - timedelta(days=period_from.weekday())
            while current <= period_to:
                bucket_end = current + timedelta(days=6)
                yield current, bucket_end, current.strftime("%d.%m")
                current += timedelta(days=7)
            return

        current = date(period_from.year, period_from.month, 1)
        while current <= period_to:
            next_month = cls._next_month(current)
            bucket_end = next_month - timedelta(days=1)
            yield current, bucket_end, current.strftime("%m.%Y")
            current = next_month

    @staticmethod
    def _next_month(value: date) -> date:
        if value.month == 12:
            return date(value.year + 1, 1, 1)
        return date(value.year, value.month + 1, 1)
