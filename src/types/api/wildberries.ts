import type { ApiMetricStatus } from './common';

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
  status: ApiMetricStatus;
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

export interface WBClassificationAuditParams {
  date_from?: string;
  date_to?: string;
  wb_account_id?: number;
  dateFrom?: string;
  dateTo?: string;
  accountId?: number;
}
