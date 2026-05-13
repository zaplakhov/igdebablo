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
