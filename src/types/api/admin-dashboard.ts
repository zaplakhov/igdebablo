export type AdminDashboardStatus = 'healthy' | 'warning' | 'critical' | 'unknown';

export interface AdminDashboardHealthCheck {
  status: AdminDashboardStatus;
  label: string;
  detail: string | null;
  checked_at: string;
}

export interface AdminDashboardSummary {
  critical_count: number;
  warning_count: number;
  degraded_sections_count: number;
  admin_users_count: number;
}

export interface AdminDashboardHealthSection {
  api: AdminDashboardHealthCheck;
  database: AdminDashboardHealthCheck;
  cache: AdminDashboardHealthCheck;
}

export interface AdminDashboardUserMetrics {
  total_users: number;
  active_users: number;
  blocked_users: number;
  admin_users: number;
  onboarding_pending_users: number;
}

export interface AdminDashboardDataMetrics {
  database_size_bytes: number | null;
  database_size_human: string;
  wb_accounts_total: number;
  wb_accounts_active: number;
  sales_rows_total: number;
  orders_rows_total: number;
}

export interface AdminDashboardSyncMetrics {
  pending_tasks: number;
  running_tasks: number;
  failed_tasks: number;
  completed_today: number;
  connected_wb_users: number;
}

export interface AdminDashboardFeatureFlags {
  status: AdminDashboardStatus;
  total_flags: number;
  force_enabled_flags: number;
  partial_rollout_flags: number;
  last_updated: string | null;
}

export interface AdminDashboardDegradedSection {
  section: string;
  status: Exclude<AdminDashboardStatus, 'healthy'>;
  message: string;
}

export interface AdminDashboardResponse {
  generated_at: string;
  overall_status: AdminDashboardStatus;
  summary: AdminDashboardSummary;
  health: AdminDashboardHealthSection;
  user_metrics: AdminDashboardUserMetrics;
  data_metrics: AdminDashboardDataMetrics;
  sync_metrics: AdminDashboardSyncMetrics;
  feature_flags: AdminDashboardFeatureFlags;
  degraded_sections: AdminDashboardDegradedSection[];
}
