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
}

export interface WBAccountCreateResponse {
  account: WBAccount;
  sync_task_id: number;
}
