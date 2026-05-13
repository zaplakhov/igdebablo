"""
Единый агрегатор dashboard v2 для первого экрана.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.models.wb_advert_stats import WBAdvertStats
from app.schemas.dashboard import DashboardOverviewResponse
from app.services.dashboard_ads_service import DashboardAdsService
from app.services.dashboard_expense_structure_service import DashboardExpenseStructureService
from app.services.dashboard_formulas_service import DashboardFormulasService
from app.services.dashboard_insights_service import DashboardInsightsService
from app.services.dashboard_kpi_facade import DashboardKpiFacade
from app.services.dashboard_sales_dynamics_service import DashboardSalesDynamicsService
from app.services.dashboard_thresholds_service import DashboardThresholdsService
from app.services.dashboard_top_leaks_service import DashboardTopLeaksService
from app.services.dashboard_waterfall_service import DashboardWaterfallService
from app.services.wb_classification_audit_service import WBClassificationAuditService
from app.services.wb_query_service import WBQueryService


class DashboardOverviewService:
    """Собирает все виджеты dashboard из одного набора строк периода."""

    @classmethod
    def build_overview(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
        sales_bucket: str = "day",
        ads_bucket: str = "week",
        top_leaks_dimension: str = "sku",
        top_leaks_limit: int = 5,
        top_leaks_offset: int = 0,
        top_leaks_sort_field: str = "gross_profit",
        top_leaks_sort_direction: str = "asc",
    ) -> DashboardOverviewResponse:
        previous_period = DashboardKpiFacade.build_previous_period(period_from, period_to)
        account_ids = DashboardKpiFacade.resolve_account_ids(db, user_id, wb_account_id)

        current_sales_rows = (
            DashboardKpiFacade.fetch_canonical_sales_rows_for_accounts(
                db,
                user_id=user_id,
                account_ids=account_ids,
                period_from=period_from,
                period_to=period_to,
                delivery_type=delivery_type,
            )
            if account_ids
            else []
        )
        previous_sales_rows = (
            DashboardKpiFacade.fetch_canonical_sales_rows_for_accounts(
                db,
                user_id=user_id,
                account_ids=account_ids,
                period_from=previous_period.from_date,
                period_to=previous_period.to_date,
                delivery_type=delivery_type,
            )
            if account_ids
            else []
        )
        current_ad_rows = cls._fetch_ad_rows(
            db,
            user_id=user_id,
            account_ids=account_ids,
            period_from=period_from,
            period_to=period_to,
        )
        previous_ad_rows = cls._fetch_ad_rows(
            db,
            user_id=user_id,
            account_ids=account_ids,
            period_from=previous_period.from_date,
            period_to=previous_period.to_date,
        )

        current_metrics = DashboardKpiFacade.build_period_metrics_from_rows(
            current_sales_rows,
            cls._sum_ad_spend(current_ad_rows),
        )
        previous_metrics = DashboardKpiFacade.build_period_metrics_from_rows(
            previous_sales_rows,
            cls._sum_ad_spend(previous_ad_rows),
        )
        threshold_config = DashboardThresholdsService.get_config(db, user_id)

        segmentation = WBQueryService.get_dashboard_segmentation_metadata(
            db=db,
            user_id=user_id,
            date_from=period_from,
            date_to=period_to,
            wb_account_id=wb_account_id,
            requested_segment=delivery_type,
        )
        classification_audit = WBClassificationAuditService.build_audit(
            db,
            user_id=user_id,
            date_from=period_from,
            date_to=period_to,
            wb_account_id=wb_account_id,
        )

        summary = DashboardKpiFacade.build_summary_from_metrics(
            period_from=period_from,
            period_to=period_to,
            previous_period=previous_period,
            current=current_metrics,
            previous=previous_metrics,
            threshold_config=threshold_config,
            segmentation=segmentation,
            classification_audit=classification_audit,
        )
        waterfall = DashboardWaterfallService.build_waterfall_from_metrics(
            current=current_metrics,
            previous=previous_metrics,
        )
        expense_structure = DashboardExpenseStructureService.build_structure_from_metrics(
            current=current_metrics,
            previous=previous_metrics,
            threshold_config=threshold_config,
        )
        top_leaks = DashboardTopLeaksService.build_top_leaks_from_rows(
            sales_rows=current_sales_rows,
            ad_rows=current_ad_rows,
            threshold_config=threshold_config,
            period_from=period_from,
            period_to=period_to,
            dimension=top_leaks_dimension,
            limit=top_leaks_limit,
            offset=top_leaks_offset,
            sort_field=top_leaks_sort_field,
            sort_direction=top_leaks_sort_direction,
        )
        ads_mini_pnl = DashboardAdsService.build_ads_mini_pnl_from_rows(
            sales_rows=current_sales_rows,
            ad_rows=current_ad_rows,
            period_from=period_from,
            period_to=period_to,
            bucket=ads_bucket,
        )
        sales_dynamics = DashboardSalesDynamicsService.build_dynamics_from_rows(
            sales_rows=current_sales_rows,
            ad_rows=current_ad_rows,
            period_from=period_from,
            period_to=period_to,
            bucket=sales_bucket,
        )
        summary.priority_actions = DashboardInsightsService.build_priority_actions(
            summary=summary,
            waterfall=waterfall,
            expense_structure=expense_structure,
            top_leaks=top_leaks,
            ads_mini_pnl=ads_mini_pnl,
            sales_dynamics=sales_dynamics,
        )

        return DashboardOverviewResponse(
            summary=summary,
            waterfall=waterfall,
            expense_structure=expense_structure,
            top_leaks=top_leaks,
            ads_mini_pnl=ads_mini_pnl,
            sales_dynamics=sales_dynamics,
        )

    @staticmethod
    def _fetch_ad_rows(
        db: Session,
        *,
        user_id: int,
        account_ids: list[int],
        period_from: date,
        period_to: date,
    ) -> list[WBAdvertStats]:
        if not account_ids:
            return []

        return (
            db.query(WBAdvertStats)
            .filter(
                WBAdvertStats.user_id == user_id,
                WBAdvertStats.wb_account_id.in_(account_ids),
                WBAdvertStats.date >= period_from,
                WBAdvertStats.date <= period_to,
            )
            .all()
        )

    @staticmethod
    def _sum_ad_spend(ad_rows: list[WBAdvertStats]) -> Decimal:
        return sum(
            (DashboardFormulasService.to_decimal(getattr(row, "spend", None)) for row in ad_rows),
            Decimal("0"),
        )
