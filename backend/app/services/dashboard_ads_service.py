"""
Сервис mini-PnL рекламы для dashboard v2.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.models.sales_data import SalesData
from app.models.wb_advert_stats import WBAdvertStats
from app.schemas.dashboard import (
    DashboardAdsMiniPnlResponse,
    DashboardAdsMiniPnlSeriesItem,
    DashboardAdsMiniPnlTotals,
)
from app.services.dashboard_formulas_service import DashboardFormulasService
from app.services.dashboard_kpi_facade import DashboardKpiFacade, PeriodMetricTotals


class DashboardAdsService:
    @classmethod
    def build_ads_mini_pnl(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
        bucket: str = "week",
    ) -> DashboardAdsMiniPnlResponse:
        account_ids, sales_rows = DashboardKpiFacade.fetch_canonical_sales_rows(
            db,
            user_id=user_id,
            period_from=period_from,
            period_to=period_to,
            wb_account_id=wb_account_id,
            delivery_type=delivery_type,
        )
        if not account_ids:
            return DashboardAdsMiniPnlResponse(
                has_data=False,
                totals=DashboardAdsMiniPnlTotals(ad_spend="0", drr_pct=None, roas=None, profit_contribution="0"),
                series=[],
            )

        ad_rows = db.query(WBAdvertStats).filter(
            WBAdvertStats.user_id == user_id,
            WBAdvertStats.wb_account_id.in_(account_ids),
            WBAdvertStats.date >= period_from,
            WBAdvertStats.date <= period_to,
        ).all()

        return cls.build_ads_mini_pnl_from_rows(
            sales_rows=sales_rows,
            ad_rows=ad_rows,
            period_from=period_from,
            period_to=period_to,
            bucket=bucket,
        )

    @classmethod
    def build_ads_mini_pnl_from_rows(
        cls,
        *,
        sales_rows: list[SalesData],
        ad_rows: list[WBAdvertStats],
        period_from: date,
        period_to: date,
        bucket: str,
    ) -> DashboardAdsMiniPnlResponse:
        if not sales_rows and not ad_rows:
            return DashboardAdsMiniPnlResponse(
                has_data=False,
                totals=DashboardAdsMiniPnlTotals(ad_spend="0", drr_pct=None, roas=None, profit_contribution="0"),
                series=[],
            )

        totals = PeriodMetricTotals()
        per_day_profit: dict[date, Decimal] = defaultdict(lambda: Decimal("0"))
        per_day_revenue: dict[date, Decimal] = defaultdict(lambda: Decimal("0"))

        for row in sales_rows:
            contribution = DashboardKpiFacade.build_sales_row_contribution(row)
            totals.add_contribution(contribution)
            per_day_revenue[contribution.row_date] += contribution.revenue
            per_day_profit[contribution.row_date] += contribution.gross_profit

        ad_spend = Decimal("0")
        per_day_spend: dict[date, Decimal] = defaultdict(lambda: Decimal("0"))
        for row in ad_rows:
            spend = DashboardFormulasService.to_decimal(getattr(row, "spend", None))
            ad_spend += spend
            per_day_spend[row.date] += spend
            per_day_profit[row.date] -= spend

        period_metrics = totals.to_period_metrics(ad_spend)

        drr = DashboardFormulasService.ratio(ad_spend, period_metrics.revenue).value
        roas = DashboardFormulasService.ratio(period_metrics.revenue, ad_spend, multiplier=Decimal("1")).value

        bucket_days = 1 if bucket == "day" else 7 if bucket == "week" else 30
        series: list[DashboardAdsMiniPnlSeriesItem] = []
        cursor = period_from
        while cursor <= period_to:
            bucket_end = min(cursor + timedelta(days=bucket_days - 1), period_to)
            spend_sum = Decimal("0")
            revenue_sum = Decimal("0")
            profit_sum = Decimal("0")
            day = cursor
            while day <= bucket_end:
                spend_sum += per_day_spend.get(day, Decimal("0"))
                revenue_sum += per_day_revenue.get(day, Decimal("0"))
                profit_sum += per_day_profit.get(day, Decimal("0"))
                day += timedelta(days=1)

            series.append(
                DashboardAdsMiniPnlSeriesItem(
                    bucket_start=cursor.isoformat(),
                    ad_spend=DashboardFormulasService.to_string(spend_sum) or "0",
                    revenue=DashboardFormulasService.to_string(revenue_sum) or "0",
                    gross_profit=DashboardFormulasService.to_string(profit_sum) or "0",
                )
            )
            cursor = bucket_end + timedelta(days=1)

        return DashboardAdsMiniPnlResponse(
            has_data=len(ad_rows) > 0,
            totals=DashboardAdsMiniPnlTotals(
                ad_spend=DashboardFormulasService.to_string(ad_spend) or "0",
                drr_pct=DashboardFormulasService.to_string(drr),
                roas=DashboardFormulasService.to_string(roas),
                profit_contribution=DashboardFormulasService.to_string(period_metrics.gross_profit) or "0",
            ),
            series=series,
        )
