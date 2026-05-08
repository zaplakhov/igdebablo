"""
Сервис структуры расходов dashboard v2.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.schemas.dashboard import (
    DashboardExpenseStructureResponse,
    DashboardExpenseStructureRow,
    DashboardExpenseStructureTotals,
)
from app.services.dashboard_formulas_service import DashboardFormulasService
from app.services.dashboard_kpi_facade import DashboardKpiFacade, PeriodMetrics
from app.services.dashboard_thresholds_service import DashboardThresholdsService


class DashboardExpenseStructureService:
    ROWS = [
        ("cost", "Себестоимость"),
        ("commission", "Комиссия"),
        ("logistics", "Логистика"),
        ("storage", "Хранение"),
        ("advertising", "Реклама"),
        ("acquiring", "Эквайринг"),
        ("penalty", "Штрафы"),
    ]

    @classmethod
    def build_structure(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> DashboardExpenseStructureResponse:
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
        threshold_config = DashboardThresholdsService.get_config(db, user_id)

        return cls.build_structure_from_metrics(
            current=current,
            previous=previous,
            threshold_config=threshold_config,
        )

    @classmethod
    def build_structure_from_metrics(
        cls,
        *,
        current: PeriodMetrics,
        previous: PeriodMetrics,
        threshold_config,
    ) -> DashboardExpenseStructureResponse:
        rows: list[DashboardExpenseStructureRow] = []
        for key, label in cls.ROWS:
            current_value = getattr(current, key)
            previous_value = getattr(previous, key)
            delta_value = current_value - previous_value

            current_pct = DashboardFormulasService.ratio(current_value, current.revenue).value
            previous_pct = DashboardFormulasService.ratio(previous_value, previous.revenue).value
            delta_pct_points = None
            if current_pct is not None and previous_pct is not None:
                delta_pct_points = current_pct - previous_pct

            if key == "logistics":
                status = DashboardThresholdsService.classify_asc(current_pct, threshold_config.logistics_warn, threshold_config.logistics_critical)
            elif key == "advertising":
                status = DashboardThresholdsService.classify_asc(current_pct, threshold_config.drr_warn, threshold_config.drr_critical)
            else:
                status = "warn" if delta_value > 0 else "ok"

            rows.append(
                DashboardExpenseStructureRow(
                    key=key,
                    label=label,
                    includes_acceptance=True if key == "logistics" else None,
                    current_rub=DashboardFormulasService.to_string(current_value) or "0",
                    previous_rub=DashboardFormulasService.to_string(previous_value) or "0",
                    delta_rub=DashboardFormulasService.to_string(delta_value) or "0",
                    current_pct_revenue=DashboardFormulasService.to_string(current_pct),
                    previous_pct_revenue=DashboardFormulasService.to_string(previous_pct),
                    delta_pct_points=DashboardFormulasService.to_string(delta_pct_points),
                    status=status,
                )
            )

        total_current = current.expenses
        total_previous = previous.expenses
        total_delta = total_current - total_previous

        return DashboardExpenseStructureResponse(
            totals=DashboardExpenseStructureTotals(
                expenses_current=DashboardFormulasService.to_string(total_current) or "0",
                expenses_previous=DashboardFormulasService.to_string(total_previous) or "0",
                expenses_delta=DashboardFormulasService.to_string(total_delta) or "0",
                matches_kpi_expenses=(sum(Decimal(row.current_rub) for row in rows) == total_current),
            ),
            rows=rows,
        )
