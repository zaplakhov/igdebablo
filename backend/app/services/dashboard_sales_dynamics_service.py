"""
Сервис динамики продаж dashboard v2.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Iterable, Literal, Optional

from sqlalchemy.orm import Session

from app.models.sales_data import SalesData
from app.models.wb_advert_stats import WBAdvertStats
from app.schemas.dashboard import (
    DashboardSalesDynamicsResponse,
    DashboardSalesDynamicsSeriesItem,
)
from app.services.dashboard_formulas_service import DashboardFormulasService
from app.services.dashboard_kpi_facade import DashboardKpiFacade, PeriodMetricTotals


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
        account_ids, sales_rows = DashboardKpiFacade.fetch_canonical_sales_rows(
            db,
            user_id=user_id,
            period_from=period_from,
            period_to=period_to,
            wb_account_id=wb_account_id,
            delivery_type=delivery_type,
        )

        if account_ids:
            ad_rows = db.query(WBAdvertStats).filter(
                WBAdvertStats.user_id == user_id,
                WBAdvertStats.wb_account_id.in_(account_ids),
                WBAdvertStats.date >= period_from,
                WBAdvertStats.date <= period_to,
            ).all()
        else:
            ad_rows = []

        return cls.build_dynamics_from_rows(
            sales_rows=sales_rows,
            ad_rows=ad_rows,
            period_from=period_from,
            period_to=period_to,
            bucket=bucket,
        )

    @classmethod
    def build_dynamics_from_rows(
        cls,
        *,
        sales_rows: list[SalesData],
        ad_rows: list[WBAdvertStats],
        period_from: date,
        period_to: date,
        bucket: Bucket,
    ) -> DashboardSalesDynamicsResponse:
        bucket_ranges = list(cls._iter_buckets(period_from, period_to, bucket))
        bucket_totals = {bucket_start: PeriodMetricTotals() for bucket_start, _bucket_end, _label in bucket_ranges}
        bucket_ad_spend: dict[date, Decimal] = defaultdict(lambda: Decimal("0"))
        day_to_bucket = cls._build_day_to_bucket_map(bucket_ranges, period_from, period_to)

        for row in sales_rows:
            contribution = DashboardKpiFacade.build_sales_row_contribution(row)
            bucket_start = day_to_bucket.get(contribution.row_date)
            if bucket_start is not None:
                bucket_totals[bucket_start].add_contribution(contribution)

        for row in ad_rows:
            bucket_start = day_to_bucket.get(row.date)
            if bucket_start is not None:
                bucket_ad_spend[bucket_start] += DashboardFormulasService.to_decimal(getattr(row, "spend", None))

        series: list[DashboardSalesDynamicsSeriesItem] = []

        for bucket_start, _bucket_end, label in bucket_ranges:
            metrics = bucket_totals[bucket_start].to_period_metrics(bucket_ad_spend.get(bucket_start, Decimal("0")))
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

    @staticmethod
    def _build_day_to_bucket_map(
        bucket_ranges: list[tuple[date, date, str]],
        period_from: date,
        period_to: date,
    ) -> dict[date, date]:
        day_to_bucket: dict[date, date] = {}
        for bucket_start, bucket_end, _label in bucket_ranges:
            current = max(bucket_start, period_from)
            last_day = min(bucket_end, period_to)
            while current <= last_day:
                day_to_bucket[current] = bucket_start
                current += timedelta(days=1)
        return day_to_bucket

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
