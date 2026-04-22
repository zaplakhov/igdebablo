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
  storage_fee?: number;
  penalty?: number;
  acquiring_fee?: number;
  advertising?: number;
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
  cashback_commission_change?: number;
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
  segmentation?: DashboardSegmentationMetadata;
}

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

export interface UnitEconomics {
  sku?: string;
  category?: string;
  total_sales: number;
  total_revenue: number;
  total_cost: number;
  total_profit: number;
  avg_roi: number;
  avg_margin: number;
  items_count: number;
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
