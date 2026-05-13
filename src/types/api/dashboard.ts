import type { ApiBucket, ApiCurrency, ApiMetricStatus } from './common';
import type { DashboardSegmentationMetadata, WBClassificationAuditResponse } from './wildberries';

export type DashboardMetricStatus = ApiMetricStatus;
export type DashboardDeltaMeaning = 'improved' | 'worsened' | 'neutral';
export type DashboardInsightConfidence = 'high' | 'medium' | 'low';

export interface DashboardV2Period {
  from: string;
  to: string;
}

export interface DashboardPeriodRequest {
  period: DashboardV2Period;
  compare?: 'previous_period';
  account_id?: number;
  delivery_type?: string;
}

export interface DashboardTopLeaksSort {
  field: 'gross_profit' | 'margin_pct' | 'drr_pct' | 'logistics_pct' | 'returns_pct' | 'revenue';
  direction: 'asc' | 'desc';
}

export interface DashboardOverviewTopLeaksRequest {
  dimension?: 'sku' | 'category';
  limit?: number;
  offset?: number;
  sort?: DashboardTopLeaksSort;
}

export interface DashboardOverviewRequest extends DashboardPeriodRequest {
  sales_bucket?: ApiBucket;
  ads_bucket?: ApiBucket;
  top_leaks?: DashboardOverviewTopLeaksRequest;
}

export interface DashboardTopLeaksRequest extends DashboardPeriodRequest {
  dimension?: 'sku' | 'category';
  limit?: number;
  offset?: number;
  sort?: DashboardTopLeaksSort;
}

export interface DashboardBucketRequest extends DashboardPeriodRequest {
  bucket?: ApiBucket;
}

export interface DashboardKpiV2Card {
  key: string;
  label: string;
  current: string | null;
  previous: string | null;
  delta_abs: string | null;
  delta_pct: string | null;
  status: DashboardMetricStatus;
  meaning: DashboardDeltaMeaning;
  formula: string;
  calculation_flags: string[];
}

export interface DashboardHeroSummary {
  gross_profit: string | null;
  margin_pct: string | null;
  roi_pct: string | null;
  delta_abs: string | null;
  delta_pct: string | null;
  status: DashboardMetricStatus;
  summary: string;
  calculation_flags: string[];
}

export interface DashboardChangeItem {
  key: string;
  label: string;
  value: string | null;
  pct: string | null;
  meaning: DashboardDeltaMeaning;
}

export interface DashboardPriorityAction {
  title: string;
  description: string;
  severity: DashboardMetricStatus;
  source_key: string;
  evidence: DashboardPriorityEvidence[];
  steps: string[];
  impact: string | null;
  confidence: DashboardInsightConfidence;
}

export interface DashboardPriorityEvidence {
  label: string;
  value: string;
  tone: DashboardMetricStatus;
}

export interface DashboardWhatChanged {
  improved: DashboardChangeItem[];
  worsened: DashboardChangeItem[];
}

export interface DashboardKpiSummaryV2 {
  currency: ApiCurrency;
  period: DashboardV2Period;
  previous_period: DashboardV2Period | null;
  hero_summary: DashboardHeroSummary;
  what_changed: DashboardWhatChanged;
  priority_actions: DashboardPriorityAction[];
  cards: DashboardKpiV2Card[];
  segmentation: DashboardSegmentationMetadata;
  classification_audit: WBClassificationAuditResponse;
  ssot_version: string;
}

export interface DashboardWaterfallFactor {
  key: string;
  label: string;
  impact: string;
  includes_acceptance?: boolean | null;
}

export interface DashboardWaterfallBalanceCheck {
  sum_factors: string;
  delta_profit_total: string;
  residual: string;
  is_balanced: boolean;
}

export interface DashboardProfitWaterfallV2 {
  delta_profit_total: string;
  factors: DashboardWaterfallFactor[];
  balance_check: DashboardWaterfallBalanceCheck;
}

export interface DashboardExpenseStructureTotals {
  expenses_current: string;
  expenses_previous: string;
  expenses_delta: string;
  matches_kpi_expenses: boolean;
}

export interface DashboardExpenseStructureRow {
  key: string;
  label: string;
  includes_acceptance?: boolean | null;
  current_rub: string;
  previous_rub: string;
  delta_rub: string;
  current_pct_revenue: string | null;
  previous_pct_revenue: string | null;
  delta_pct_points: string | null;
  status: DashboardMetricStatus;
}

export interface DashboardExpenseStructureV2 {
  currency: ApiCurrency;
  totals: DashboardExpenseStructureTotals;
  rows: DashboardExpenseStructureRow[];
}

export interface DashboardTrend {
  bucket: 'day';
  values: string[];
}

export interface DashboardTopLeaksItem {
  id: string;
  name: string;
  revenue: string;
  gross_profit: string;
  margin_pct: string | null;
  drr_pct: string | null;
  logistics_pct: string | null;
  returns_pct: string | null;
  trend: DashboardTrend;
  status: DashboardMetricStatus;
  reason: string;
}

export interface DashboardTopLeaksV2 {
  dimension: 'sku' | 'category';
  total: number;
  not_enough_data: boolean;
  items: DashboardTopLeaksItem[];
}

export interface DashboardAdsMiniPnlTotals {
  ad_spend: string;
  drr_pct: string | null;
  roas: string | null;
  profit_contribution: string;
}

export interface DashboardAdsMiniPnlSeriesItem {
  bucket_start: string;
  ad_spend: string;
  revenue: string;
  gross_profit: string;
}

export interface DashboardAdsMiniPnlV2 {
  source: 'WBAdvertStats';
  has_data: boolean;
  totals: DashboardAdsMiniPnlTotals;
  series: DashboardAdsMiniPnlSeriesItem[];
}

export interface DashboardSalesDynamicsSeriesItem {
  bucket_start: string;
  label: string;
  sales: string;
  revenue: string;
  expenses: string;
  cost: string;
  gross_profit: string;
  returns: string;
}

export interface DashboardSalesDynamicsV2 {
  currency: ApiCurrency;
  bucket: ApiBucket;
  series: DashboardSalesDynamicsSeriesItem[];
  ssot_version: string;
}

export interface DashboardOverviewV2 {
  summary: DashboardKpiSummaryV2;
  waterfall: DashboardProfitWaterfallV2;
  expense_structure: DashboardExpenseStructureV2;
  top_leaks: DashboardTopLeaksV2;
  ads_mini_pnl: DashboardAdsMiniPnlV2;
  sales_dynamics: DashboardSalesDynamicsV2;
}
