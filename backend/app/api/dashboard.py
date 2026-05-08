"""
Dashboard v2 API.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_active_user
from app.database import get_db
from app.models.user import User
from app.schemas.dashboard import DashboardKpiSummaryRequest, DashboardKpiSummaryResponse
from app.schemas.dashboard import (
    DashboardAdsMiniPnlRequest,
    DashboardAdsMiniPnlResponse,
    DashboardExpenseStructureRequest,
    DashboardExpenseStructureResponse,
    DashboardOverviewRequest,
    DashboardOverviewResponse,
    DashboardProfitWaterfallRequest,
    DashboardProfitWaterfallResponse,
    DashboardSalesDynamicsRequest,
    DashboardSalesDynamicsResponse,
    DashboardTopLeaksRequest,
    DashboardTopLeaksResponse,
)
from app.services.dashboard_ads_service import DashboardAdsService
from app.services.dashboard_expense_structure_service import DashboardExpenseStructureService
from app.services.dashboard_kpi_facade import DashboardKpiFacade
from app.services.dashboard_overview_service import DashboardOverviewService
from app.services.dashboard_sales_dynamics_service import DashboardSalesDynamicsService
from app.services.dashboard_top_leaks_service import DashboardTopLeaksService
from app.services.dashboard_waterfall_service import DashboardWaterfallService


router = APIRouter()


@router.post("/overview", response_model=DashboardOverviewResponse)
async def get_dashboard_overview(
    payload: DashboardOverviewRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> DashboardOverviewResponse:
    return DashboardOverviewService.build_overview(
        db,
        user_id=current_user.id,
        period_from=payload.period.from_date,
        period_to=payload.period.to_date,
        wb_account_id=payload.account_id,
        delivery_type=payload.delivery_type,
        sales_bucket=payload.sales_bucket,
        ads_bucket=payload.ads_bucket,
        top_leaks_dimension=payload.top_leaks.dimension,
        top_leaks_limit=payload.top_leaks.limit,
        top_leaks_offset=payload.top_leaks.offset,
        top_leaks_sort_field=payload.top_leaks.sort.field,
        top_leaks_sort_direction=payload.top_leaks.sort.direction,
    )


@router.post("/kpi-summary", response_model=DashboardKpiSummaryResponse)
async def get_dashboard_kpi_summary(
    payload: DashboardKpiSummaryRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> DashboardKpiSummaryResponse:
    return DashboardKpiFacade.build_summary(
        db,
        user_id=current_user.id,
        period_from=payload.period.from_date,
        period_to=payload.period.to_date,
        wb_account_id=payload.account_id,
        delivery_type=payload.delivery_type,
    )


@router.post("/profit-waterfall", response_model=DashboardProfitWaterfallResponse)
async def get_dashboard_profit_waterfall(
    payload: DashboardProfitWaterfallRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> DashboardProfitWaterfallResponse:
    return DashboardWaterfallService.build_waterfall(
        db,
        user_id=current_user.id,
        period_from=payload.period.from_date,
        period_to=payload.period.to_date,
        wb_account_id=payload.account_id,
        delivery_type=payload.delivery_type,
    )


@router.post("/expense-structure", response_model=DashboardExpenseStructureResponse)
async def get_dashboard_expense_structure(
    payload: DashboardExpenseStructureRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> DashboardExpenseStructureResponse:
    return DashboardExpenseStructureService.build_structure(
        db,
        user_id=current_user.id,
        period_from=payload.period.from_date,
        period_to=payload.period.to_date,
        wb_account_id=payload.account_id,
        delivery_type=payload.delivery_type,
    )


@router.post("/top-leaks", response_model=DashboardTopLeaksResponse)
async def get_dashboard_top_leaks(
    payload: DashboardTopLeaksRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> DashboardTopLeaksResponse:
    return DashboardTopLeaksService.build_top_leaks(
        db,
        user_id=current_user.id,
        period_from=payload.period.from_date,
        period_to=payload.period.to_date,
        wb_account_id=payload.account_id,
        delivery_type=payload.delivery_type,
        dimension=payload.dimension,
        limit=payload.limit,
        offset=payload.offset,
        sort_field=payload.sort.field,
        sort_direction=payload.sort.direction,
    )


@router.post("/ads-mini-pnl", response_model=DashboardAdsMiniPnlResponse)
async def get_dashboard_ads_mini_pnl(
    payload: DashboardAdsMiniPnlRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> DashboardAdsMiniPnlResponse:
    return DashboardAdsService.build_ads_mini_pnl(
        db,
        user_id=current_user.id,
        period_from=payload.period.from_date,
        period_to=payload.period.to_date,
        wb_account_id=payload.account_id,
        delivery_type=payload.delivery_type,
        bucket=payload.bucket,
    )


@router.post("/sales-dynamics", response_model=DashboardSalesDynamicsResponse)
async def get_dashboard_sales_dynamics(
    payload: DashboardSalesDynamicsRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> DashboardSalesDynamicsResponse:
    return DashboardSalesDynamicsService.build_dynamics(
        db,
        user_id=current_user.id,
        period_from=payload.period.from_date,
        period_to=payload.period.to_date,
        wb_account_id=payload.account_id,
        delivery_type=payload.delivery_type,
        bucket=payload.bucket,
    )
