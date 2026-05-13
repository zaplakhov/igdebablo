"""
Pydantic схемы для Dashboard v2.
"""
from __future__ import annotations

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.wb import DashboardSegmentationMetadata, WBClassificationAuditResponse


MetricStatus = Literal["ok", "warn", "critical"]
DeltaMeaning = Literal["improved", "worsened", "neutral"]
InsightConfidence = Literal["high", "medium", "low"]


class DashboardPeriod(BaseModel):
    from_date: date = Field(alias="from")
    to_date: date = Field(alias="to")

    class Config:
        populate_by_name = True


class DashboardKpiSummaryRequest(BaseModel):
    account_id: Optional[int] = None
    delivery_type: Optional[str] = None
    compare: Literal["previous_period"] = "previous_period"
    period: DashboardPeriod


class DashboardDelta(BaseModel):
    value: Optional[str] = None
    pct: Optional[str] = None
    meaning: DeltaMeaning = "neutral"
    calculation_flags: List[str] = Field(default_factory=list)


class DashboardKpiCard(BaseModel):
    key: str
    label: str
    current: Optional[str] = None
    previous: Optional[str] = None
    delta_abs: Optional[str] = None
    delta_pct: Optional[str] = None
    status: MetricStatus
    meaning: DeltaMeaning = "neutral"
    formula: str
    calculation_flags: List[str] = Field(default_factory=list)


class DashboardHeroSummary(BaseModel):
    gross_profit: Optional[str] = None
    margin_pct: Optional[str] = None
    roi_pct: Optional[str] = None
    delta_abs: Optional[str] = None
    delta_pct: Optional[str] = None
    status: MetricStatus
    summary: str
    calculation_flags: List[str] = Field(default_factory=list)


class DashboardChangeItem(BaseModel):
    key: str
    label: str
    value: Optional[str] = None
    pct: Optional[str] = None
    meaning: DeltaMeaning = "neutral"


class DashboardPriorityEvidence(BaseModel):
    label: str
    value: str
    tone: MetricStatus = "warn"


class DashboardPriorityAction(BaseModel):
    title: str
    description: str
    severity: MetricStatus
    source_key: str
    evidence: List[DashboardPriorityEvidence] = Field(default_factory=list)
    steps: List[str] = Field(default_factory=list)
    impact: Optional[str] = None
    confidence: InsightConfidence = "medium"


class DashboardWhatChanged(BaseModel):
    improved: List[DashboardChangeItem] = Field(default_factory=list)
    worsened: List[DashboardChangeItem] = Field(default_factory=list)


class DashboardKpiSummaryResponse(BaseModel):
    currency: Literal["RUB"] = "RUB"
    period: DashboardPeriod
    previous_period: Optional[DashboardPeriod] = None
    hero_summary: DashboardHeroSummary
    what_changed: DashboardWhatChanged
    priority_actions: List[DashboardPriorityAction] = Field(default_factory=list)
    cards: List[DashboardKpiCard] = Field(default_factory=list)
    segmentation: DashboardSegmentationMetadata
    classification_audit: WBClassificationAuditResponse
    ssot_version: str = "kpi-v2-slice-1"


class DashboardProfitWaterfallRequest(BaseModel):
    account_id: Optional[int] = None
    delivery_type: Optional[str] = None
    compare: Literal["previous_period"] = "previous_period"
    period: DashboardPeriod


class DashboardWaterfallFactor(BaseModel):
    key: str
    label: str
    impact: str
    includes_acceptance: Optional[bool] = None


class DashboardWaterfallBalanceCheck(BaseModel):
    sum_factors: str
    delta_profit_total: str
    residual: str
    is_balanced: bool


class DashboardProfitWaterfallResponse(BaseModel):
    delta_profit_total: str
    factors: List[DashboardWaterfallFactor] = Field(default_factory=list)
    balance_check: DashboardWaterfallBalanceCheck


class DashboardExpenseStructureRequest(BaseModel):
    account_id: Optional[int] = None
    delivery_type: Optional[str] = None
    compare: Literal["previous_period"] = "previous_period"
    period: DashboardPeriod


class DashboardExpenseStructureTotals(BaseModel):
    expenses_current: str
    expenses_previous: str
    expenses_delta: str
    matches_kpi_expenses: bool


class DashboardExpenseStructureRow(BaseModel):
    key: str
    label: str
    includes_acceptance: Optional[bool] = None
    current_rub: str
    previous_rub: str
    delta_rub: str
    current_pct_revenue: Optional[str] = None
    previous_pct_revenue: Optional[str] = None
    delta_pct_points: Optional[str] = None
    status: MetricStatus


class DashboardExpenseStructureResponse(BaseModel):
    currency: Literal["RUB"] = "RUB"
    totals: DashboardExpenseStructureTotals
    rows: List[DashboardExpenseStructureRow] = Field(default_factory=list)


class DashboardTopLeaksSort(BaseModel):
    field: Literal["gross_profit", "margin_pct", "drr_pct", "logistics_pct", "returns_pct", "revenue"] = "gross_profit"
    direction: Literal["asc", "desc"] = "asc"


class DashboardTopLeaksRequest(BaseModel):
    account_id: Optional[int] = None
    delivery_type: Optional[str] = None
    period: DashboardPeriod
    dimension: Literal["sku", "category"] = "sku"
    limit: int = 5
    offset: int = 0
    sort: DashboardTopLeaksSort = Field(default_factory=DashboardTopLeaksSort)


class DashboardTrend(BaseModel):
    bucket: Literal["day"] = "day"
    values: List[str] = Field(default_factory=list)


class DashboardTopLeaksItem(BaseModel):
    id: str
    name: str
    revenue: str
    gross_profit: str
    margin_pct: Optional[str] = None
    drr_pct: Optional[str] = None
    logistics_pct: Optional[str] = None
    returns_pct: Optional[str] = None
    trend: DashboardTrend
    status: MetricStatus
    reason: str


class DashboardTopLeaksResponse(BaseModel):
    dimension: Literal["sku", "category"]
    total: int
    not_enough_data: bool = False
    items: List[DashboardTopLeaksItem] = Field(default_factory=list)


class DashboardAdsMiniPnlRequest(BaseModel):
    account_id: Optional[int] = None
    delivery_type: Optional[str] = None
    period: DashboardPeriod
    bucket: Literal["day", "week", "month"] = "week"


class DashboardAdsMiniPnlTotals(BaseModel):
    ad_spend: str
    drr_pct: Optional[str] = None
    roas: Optional[str] = None
    profit_contribution: str


class DashboardAdsMiniPnlSeriesItem(BaseModel):
    bucket_start: str
    ad_spend: str
    revenue: str
    gross_profit: str


class DashboardAdsMiniPnlResponse(BaseModel):
    source: Literal["WBAdvertStats"] = "WBAdvertStats"
    has_data: bool = True
    totals: DashboardAdsMiniPnlTotals
    series: List[DashboardAdsMiniPnlSeriesItem] = Field(default_factory=list)


class DashboardSalesDynamicsRequest(BaseModel):
    account_id: Optional[int] = None
    delivery_type: Optional[str] = None
    period: DashboardPeriod
    bucket: Literal["day", "week", "month"] = "day"


class DashboardSalesDynamicsSeriesItem(BaseModel):
    bucket_start: str
    label: str
    sales: str
    revenue: str
    expenses: str
    cost: str
    gross_profit: str
    returns: str


class DashboardSalesDynamicsResponse(BaseModel):
    currency: Literal["RUB"] = "RUB"
    bucket: Literal["day", "week", "month"]
    series: List[DashboardSalesDynamicsSeriesItem] = Field(default_factory=list)
    ssot_version: str = "dashboard-v2-formulas"


class DashboardOverviewTopLeaksRequest(BaseModel):
    dimension: Literal["sku", "category"] = "sku"
    limit: int = 5
    offset: int = 0
    sort: DashboardTopLeaksSort = Field(default_factory=DashboardTopLeaksSort)


class DashboardOverviewRequest(BaseModel):
    account_id: Optional[int] = None
    delivery_type: Optional[str] = None
    compare: Literal["previous_period"] = "previous_period"
    period: DashboardPeriod
    sales_bucket: Literal["day", "week", "month"] = "day"
    ads_bucket: Literal["day", "week", "month"] = "week"
    top_leaks: DashboardOverviewTopLeaksRequest = Field(default_factory=DashboardOverviewTopLeaksRequest)


class DashboardOverviewResponse(BaseModel):
    summary: DashboardKpiSummaryResponse
    waterfall: DashboardProfitWaterfallResponse
    expense_structure: DashboardExpenseStructureResponse
    top_leaks: DashboardTopLeaksResponse
    ads_mini_pnl: DashboardAdsMiniPnlResponse
    sales_dynamics: DashboardSalesDynamicsResponse
