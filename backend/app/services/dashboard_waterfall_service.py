"""
Сервис факторной декомпозиции изменения прибыли.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.schemas.dashboard import (
    DashboardProfitWaterfallResponse,
    DashboardWaterfallBalanceCheck,
    DashboardWaterfallFactor,
)
from app.services.dashboard_formulas_service import DashboardFormulasService
from app.services.dashboard_kpi_facade import DashboardKpiFacade, PeriodMetrics


class DashboardWaterfallService:
    @classmethod
    def build_waterfall(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> DashboardProfitWaterfallResponse:
        previous_period = DashboardKpiFacade.build_previous_period(period_from, period_to)
        current = DashboardKpiFacade.calculate_period_metrics(
            db,
            user_id=user_id,
            period_from=period_from,
            period_to=period_to,
            wb_account_id=wb_account_id,
            delivery_type=delivery_type,
        )
        previous = DashboardKpiFacade.calculate_period_metrics(
            db,
            user_id=user_id,
            period_from=previous_period.from_date,
            period_to=previous_period.to_date,
            wb_account_id=wb_account_id,
            delivery_type=delivery_type,
        )

        return cls.build_waterfall_from_metrics(current=current, previous=previous)

    @staticmethod
    def build_waterfall_from_metrics(
        *,
        current: PeriodMetrics,
        previous: PeriodMetrics,
    ) -> DashboardProfitWaterfallResponse:
        delta_sold = current.sold - previous.sold
        delta_returns = current.returns - previous.returns
        delta_cost = current.cost - previous.cost
        delta_commission = current.commission - previous.commission
        delta_logistics = current.logistics - previous.logistics
        delta_storage = current.storage - previous.storage
        delta_advertising = current.advertising - previous.advertising
        delta_acquiring = current.acquiring - previous.acquiring
        delta_penalty = current.penalty - previous.penalty

        factors = [
            DashboardWaterfallFactor(key="revenue", label="Выручка", impact=DashboardFormulasService.to_string(delta_sold) or "0"),
            DashboardWaterfallFactor(key="cost", label="Себестоимость", impact=DashboardFormulasService.to_string(-delta_cost) or "0"),
            DashboardWaterfallFactor(key="commission", label="Комиссия", impact=DashboardFormulasService.to_string(-delta_commission) or "0"),
            DashboardWaterfallFactor(
                key="logistics",
                label="Логистика",
                impact=DashboardFormulasService.to_string(-delta_logistics) or "0",
                includes_acceptance=True,
            ),
            DashboardWaterfallFactor(key="storage", label="Хранение", impact=DashboardFormulasService.to_string(-delta_storage) or "0"),
            DashboardWaterfallFactor(key="advertising", label="Реклама", impact=DashboardFormulasService.to_string(-delta_advertising) or "0"),
            DashboardWaterfallFactor(key="acquiring", label="Эквайринг", impact=DashboardFormulasService.to_string(-delta_acquiring) or "0"),
            DashboardWaterfallFactor(key="penalty", label="Штрафы", impact=DashboardFormulasService.to_string(-delta_penalty) or "0"),
            DashboardWaterfallFactor(key="returns", label="Возвраты", impact=DashboardFormulasService.to_string(-delta_returns) or "0"),
        ]

        sum_factors = sum(Decimal(factor.impact) for factor in factors)
        delta_profit_total = current.gross_profit - previous.gross_profit
        residual = delta_profit_total - sum_factors

        return DashboardProfitWaterfallResponse(
            delta_profit_total=DashboardFormulasService.to_string(delta_profit_total) or "0",
            factors=factors,
            balance_check=DashboardWaterfallBalanceCheck(
                sum_factors=DashboardFormulasService.to_string(sum_factors) or "0",
                delta_profit_total=DashboardFormulasService.to_string(delta_profit_total) or "0",
                residual=DashboardFormulasService.to_string(residual) or "0",
                is_balanced=residual == Decimal("0"),
            ),
        )
