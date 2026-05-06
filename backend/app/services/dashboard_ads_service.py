"""
Сервис mini-PnL рекламы для dashboard v2.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.sales_data import SalesData
from app.models.wb_account import WBAccount
from app.models.wb_advert_stats import WBAdvertStats
from app.schemas.dashboard import (
    DashboardAdsMiniPnlResponse,
    DashboardAdsMiniPnlSeriesItem,
    DashboardAdsMiniPnlTotals,
)
from app.services.dashboard_formulas_service import DashboardFormulasService
from app.services.dashboard_kpi_facade import DashboardKpiFacade


class DashboardAdsService:
    @classmethod
    def _get_account_ids(cls, db: Session, user_id: int, wb_account_id: Optional[int]) -> list[int]:
        query = db.query(WBAccount.id).filter(WBAccount.user_id == user_id)
        if wb_account_id is not None:
            query = query.filter(WBAccount.id == wb_account_id)
        return [account_id for (account_id,) in query.all()]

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
        account_ids = cls._get_account_ids(db, user_id, wb_account_id)
        if not account_ids:
            return DashboardAdsMiniPnlResponse(
                has_data=False,
                totals=DashboardAdsMiniPnlTotals(ad_spend="0", drr_pct=None, roas=None, profit_contribution="0"),
                series=[],
            )

        sales_query = db.query(SalesData).filter(
            SalesData.user_id == user_id,
            SalesData.sale_dt >= period_from,
            SalesData.sale_dt <= period_to,
            SalesData.wb_account_id.in_(account_ids),
        )
        if delivery_type:
            sales_query = sales_query.filter(SalesData.delivery_type == delivery_type)
        sales_query = DashboardKpiFacade.apply_canonical_pnl_filter(
            db,
            sales_query,
            account_ids=account_ids,
            period_from=period_from,
            period_to=period_to,
        )
        sales_rows = sales_query.all()

        sold = Decimal("0")
        returns = Decimal("0")
        cost = Decimal("0")
        commission = Decimal("0")
        logistics = Decimal("0")
        storage = Decimal("0")
        acquiring = Decimal("0")
        penalty = Decimal("0")
        per_day_profit: dict[date, Decimal] = defaultdict(lambda: Decimal("0"))
        per_day_revenue: dict[date, Decimal] = defaultdict(lambda: Decimal("0"))

        for row in sales_rows:
            row_date = row.sale_dt
            price = DashboardFormulasService.to_decimal(getattr(row, "price", None))
            quantity = abs(int(getattr(row, "quantity", 0) or 0)) or 1
            op_type = DashboardKpiFacade._row_operation_type(row)
            payment_reason = str(getattr(row, "payment_reason", "") or "")
            document_type = str(getattr(row, "document_type", "") or "")
            is_sale = DashboardKpiFacade._is_sale_row(op_type, payment_reason, document_type, row)
            is_return = DashboardKpiFacade._is_return_row(op_type, payment_reason, document_type, row)
            gross_value = price * quantity

            if is_sale:
                row_revenue = gross_value
                sold += row_revenue
                per_day_revenue[row_date] += row_revenue
            if is_return:
                row_return = gross_value
                returns += row_return
                per_day_revenue[row_date] -= row_return

            row_cost = DashboardFormulasService.to_decimal(getattr(row, "cost_price", None)) if is_sale else Decimal("0")
            row_commission = Decimal("0")
            if is_sale or is_return:
                sign = Decimal("-1") if is_return else Decimal("1")
                row_commission += sign * DashboardKpiFacade._row_marketplace_commission_value(row, gross_value)
            elif DashboardKpiFacade._is_commission_row(op_type, is_sale, is_return):
                row_commission += DashboardFormulasService.to_decimal(getattr(row, "commission", None))
            if not (is_sale or is_return) and DashboardKpiFacade._is_commission_adjustment_row(op_type):
                row_commission += DashboardFormulasService.to_decimal(getattr(row, "cashback_commission_change", None))
            row_logistics = DashboardFormulasService.to_decimal(getattr(row, "logistics", None)) if DashboardKpiFacade._is_logistics_row(op_type, is_sale, is_return) else Decimal("0")
            row_storage = DashboardFormulasService.to_decimal(getattr(row, "storage_fee", None)) if DashboardKpiFacade._is_storage_row(op_type) else Decimal("0")
            row_acquiring = DashboardFormulasService.to_decimal(getattr(row, "acquiring_fee", None)) if DashboardKpiFacade._is_acquiring_row(op_type, is_sale, is_return) else Decimal("0")
            if is_return:
                row_acquiring = -abs(row_acquiring)
            row_penalty = abs(DashboardFormulasService.to_decimal(getattr(row, "penalty", None))) if DashboardKpiFacade._is_penalty_row(op_type) else Decimal("0")

            cost += row_cost
            commission += row_commission
            logistics += row_logistics
            storage += row_storage
            acquiring += row_acquiring
            penalty += row_penalty
            per_day_profit[row_date] -= row_cost + row_commission + row_logistics + row_storage + row_acquiring + row_penalty

        ad_rows = db.query(WBAdvertStats).filter(
            WBAdvertStats.user_id == user_id,
            WBAdvertStats.wb_account_id.in_(account_ids),
            WBAdvertStats.date >= period_from,
            WBAdvertStats.date <= period_to,
        ).all()

        ad_spend = Decimal("0")
        per_day_spend: dict[date, Decimal] = defaultdict(lambda: Decimal("0"))
        for row in ad_rows:
            spend = DashboardFormulasService.to_decimal(getattr(row, "spend", None))
            ad_spend += spend
            per_day_spend[row.date] += spend
            per_day_profit[row.date] -= spend

        revenue = DashboardFormulasService.revenue(sold, returns)
        expenses = DashboardFormulasService.expenses(
            cost=cost,
            commission=commission,
            logistics=logistics,
            storage=storage,
            advertising=ad_spend,
            acquiring=acquiring,
            penalty=penalty,
        )
        gross_profit = DashboardFormulasService.gross_profit(revenue, expenses)

        drr = DashboardFormulasService.ratio(ad_spend, revenue).value
        roas = DashboardFormulasService.ratio(revenue, ad_spend, multiplier=Decimal("1")).value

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
                profit_contribution=DashboardFormulasService.to_string(gross_profit) or "0",
            ),
            series=series,
        )
