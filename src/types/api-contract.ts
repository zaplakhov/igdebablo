export type UserGroup = 'admin' | 'moderator' | 'subscription' | 'free';

export interface User {
  id: number;
  email: string;
  nickname: string | null;
  is_admin: boolean;
  user_group: UserGroup;
  is_superadmin: boolean;
  can_manage_users: boolean;
  can_change_user_groups: boolean;
  is_impersonating: boolean;
  impersonator_user_id: number | null;
  impersonator_email: string | null;
  can_return_to_impersonator: boolean;
  is_active: boolean;
  telegram_id: string | null;
  tax_accounting: string | null;
  onboarding_completed: boolean;
  created_at: string;
  updated_at: string;
}

export type AuthLogoutMode = 'logged_out' | 'restored_admin';

export interface AuthLogoutResponse {
  mode: AuthLogoutMode;
  user: User | null;
  message: string;
}

export interface WBAccount {
  id: number;
  user_id: number;
  seller_id: string | null;
  is_active: boolean;
  created_at: string;
  last_sync_at: string | null;
  is_fully_synced: boolean;
  first_sync_task_id: number | null;
}

export interface SalesData {
  id: number;
  nm_id: string;
  sku: string | null;
  sale_dt: string;
  price: number;
  quantity: number;
  commission: number;
  logistics: number;
  delivery_rub: number;
  delivery_service?: number;
  paid_acceptance?: number;
  storage_fee?: number;
  deduction?: number;
  penalty?: number;
  acquiring_fee?: number;
  advertising?: number;
  additional_payment?: number;
  cashback_commission_change?: number;
  retail_amount?: number;
  cost_price: number | null;
  profit: number | null;
  roi: number | null;
  margin: number | null;
  category: string | null;
  brand: string | null;
  delivery_type: string | null;
  operation_type?: string;
  payment_reason?: string;
  document_type?: string;
  srid?: string;
  for_pay_amount?: number;
  wb_rrd_id?: string;
  raw_operation_name?: string;
  raw_doc_type?: string;
  source_api?: string;
  classification_confidence?: number;
  classification_reason?: string;
  is_pnl_included?: boolean;
  needs_classification_review?: boolean;
}

export interface DashboardKPIs {
  sales: number;
  revenue: number;
  cost: number;
  expenses: number;
  gross_profit: number;
  net_profit: number;
  returns: number;
  returns_percent: number;
  advertising?: number;
  returns_quantity?: number;
  ordered?: number;
  ordered_quantity?: number;
  kpi_statuses?: Record<string, 'ok' | 'warn' | 'critical'>;
  segmentation?: DashboardSegmentationMetadata;
}

export type DashboardMetricStatus = 'ok' | 'warn' | 'critical';
export type DashboardDeltaMeaning = 'improved' | 'worsened' | 'neutral';

export interface DashboardV2Period {
  from: string;
  to: string;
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
}

export interface DashboardWhatChanged {
  improved: DashboardChangeItem[];
  worsened: DashboardChangeItem[];
}

export interface WBClassificationAuditExample {
  id: number;
  sale_dt: string;
  nm_id: string;
  sku: string | null;
  operation_type: string | null;
  payment_reason: string | null;
  document_type: string | null;
  wb_rrd_id: string | null;
  srid: string | null;
  money_value: string;
  classification_reason: string | null;
}

export interface WBClassificationAuditResponse {
  status: DashboardMetricStatus;
  total_rows: number;
  classified_rows: number;
  sale_inferred_rows: number;
  unclassified_money_flow_rows: number;
  other_rows: number;
  other_money_rows: number;
  needs_review_rows: number;
  money_outside_pnl: string;
  source_api_distribution: Record<string, number>;
  reconciliation_status: string;
  reconciliation_details: Record<string, string>;
  examples: WBClassificationAuditExample[];
}

export interface DashboardKpiSummaryV2 {
  currency: 'RUB';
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
  currency: 'RUB';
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
  currency: 'RUB';
  bucket: 'day' | 'week' | 'month';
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

export interface KPIThresholds {
  id: number;
  user_id: number;
  margin_warn: number;
  margin_critical: number;
  drr_warn: number;
  drr_critical: number;
  returns_warn: number;
  returns_critical: number;
  logistics_warn: number;
  logistics_critical: number;
}

export type KPIThresholdsUpdate = Omit<KPIThresholds, 'id' | 'user_id'>;

export interface DashboardSegmentOption {
  code: string;
  label: string;
  confidence: string;
}

export interface DashboardSegmentationMetadata {
  dimension_key: string;
  dimension_label: string;
  supports_global_segment_filter: boolean;
  support_level: string;
  available_segments: DashboardSegmentOption[];
  unsupported_kpis: string[];
  requested_segment?: string | null;
  applied_segment?: string | null;
  message?: string | null;
}

export interface SyncTask {
  id: number;
  wb_account_id: number;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  message: string | null;
  date_from: string | null;
  date_to: string | null;
  records_imported: number;
  total_records: number;
  error_message: string | null;
  status_reason?: string | null;
  retry_in_seconds?: number | null;
  cooldown_until?: string | null;
}

export interface WBAccountCreateResponse {
  account: WBAccount;
  sync_task_id: number;
}

export type NotificationSeverity = 'critical' | 'warning' | 'info';

export type NotificationDeliveryMode = 'instant' | 'business_hours' | 'digest';

export interface NotificationQuietHoursSettings {
  enabled: boolean;
  start: string;
  end: string;
  timezone: string;
}

export interface NotificationDigestSettings {
  enabled: boolean;
  time: string;
  slots: string[];
  timezone: string;
}

export interface NotificationRuleConfig {
  rule_code: string;
  title: string;
  description: string;
  severity: NotificationSeverity;
  delivery_mode: NotificationDeliveryMode;
  is_enabled: boolean;
  threshold: number | null;
  threshold_mode: 'static' | 'baseline_relative';
  baseline_window_days: number | null;
  baseline_ratio: number | null;
  recovery_threshold: number | null;
  cooldown_hours: number;
  lookback_days: number;
  sample_guard: number;
  scope_type: string;
}

export interface NotificationRulePatch {
  is_enabled?: boolean;
  delivery_mode?: NotificationDeliveryMode;
  threshold?: number | null;
  threshold_mode?: 'static' | 'baseline_relative';
  baseline_window_days?: number | null;
  baseline_ratio?: number | null;
  recovery_threshold?: number | null;
  cooldown_hours?: number;
  lookback_days?: number;
  sample_guard?: number;
}

export interface NotificationChannelStatus {
  telegram_connected: boolean;
  telegram_target: string | null;
  delivery_source: string;
}

export interface NotificationSettingsResponse {
  id: number;
  is_active: boolean;
  preset: string;
  critical_override: boolean;
  quiet_hours: NotificationQuietHoursSettings;
  digest: NotificationDigestSettings;
  channel: NotificationChannelStatus;
  rules: NotificationRuleConfig[];
  summary: {
    enabled_rules: string[];
    instant_rules: string[];
    business_hours_rules: string[];
    digest_rules: string[];
    quiet_hours: NotificationQuietHoursSettings;
    digest: NotificationDigestSettings;
  };
  last_check_at: string | null;
  last_test_at: string | null;
  last_digest_at: string | null;
}

export interface NotificationLogResponse {
  id: number;
  rule_code: string;
  severity: NotificationSeverity;
  state: string;
  title: string;
  summary: string;
  message: string;
  fingerprint: string | null;
  scope_type: string | null;
  scope_key: string | null;
  scope_label: string | null;
  delivery_mode: NotificationDeliveryMode;
  channels: Record<string, unknown>;
  payload: Record<string, unknown>;
  what_happened: string;
  why_it_matters: string;
  actions: string[];
  cta: {
    label: string;
    route: string;
  } | null;
  repeat_count: number;
  triggered_at: string;
  read_at: string | null;
  cleared_at: string | null;
  recovered_at: string | null;
}

export interface NotificationUnreadSummaryResponse {
  unread_total: number;
  unread_critical: number;
  unread_warning: number;
  unread_info: number;
  unread_new: number;
  unread_active: number;
  unread_recovered: number;
  unread_digest: number;
  unread_delivery_failed: number;
  latest_event_at: string | null;
}

export interface NotificationActionResponse {
  affected: number;
  unread_summary: NotificationUnreadSummaryResponse;
}

export interface NotificationBulkActionRequest {
  ids?: number[];
  all?: boolean;
}

export interface NotificationTestResponse {
  ok: boolean;
  delivery_status: string;
  log_id: number;
  message: string;
}

export interface NotificationCheckResult {
  rule_code: string;
  fingerprint: string;
  severity: NotificationSeverity;
  state: string;
  delivery_mode: NotificationDeliveryMode;
  summary: string;
  telegram_status: string;
}

export interface NotificationCheckResponse {
  checked: boolean;
  alerts_sent: number;
  results: NotificationCheckResult[];
}

export interface NotificationSettingsUpdate {
  is_active?: boolean;
  preset?: string;
  critical_override?: boolean;
  quiet_hours?: NotificationQuietHoursSettings;
  digest?: NotificationDigestSettings;
  rules?: Record<string, NotificationRulePatch>;
}
